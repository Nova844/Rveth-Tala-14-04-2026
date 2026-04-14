# Database Developer Guide

This guide provides instructions for developers on how to connect to, manage, and interact with the databases used in the RVETH Financial Assistant project.

## 1. Overview

The project uses a hybrid database approach:

-   **PostgreSQL (AWS RDS):** Serves as the primary relational database for core business data like users, businesses, transactions, and invoices. The schema is managed via SQLAlchemy ORM.
-   **Amazon DynamoDB:** Used for NoSQL data that requires high-speed access, such as conversation history and user session management.

Direct access to the RDS instance from the public internet is prohibited for security reasons. All connections must be made through a secure **SSM (Systems Manager) tunnel** via a bastion host.

## 2. Connecting to the PostgreSQL Database

To connect to the PostgreSQL database, you must manually establish a secure tunnel using AWS SSM. The following steps will guide you through setting up the required environment variables and starting the session.

### Prerequisites

-   AWS CLI installed and configured with appropriate credentials.
-   The [Session Manager plugin for the AWS CLI](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) must be installed.
-   `jq` must be installed to parse JSON from AWS CLI commands.

### Step 1: Set Up Environment Variables

Open your terminal and paste the following commands. These variables define the core configuration and then use the AWS CLI to dynamically fetch the required infrastructure IDs based on your environment.

```bash
# --- AWS & Project Configuration ---
export REGION="eu-west-1"
export ENV="dev"
export PROJECT="tala-financial"
export LOCAL_PORT="5433"

echo "🔍 Fetching infrastructure details from AWS..."

# --- Dynamically Fetch Infrastructure Identifiers ---
# Fetch the running Bastion Host's Instance ID using its name tag
export BASTION_ID=$(aws ec2 describe-instances --filters "Name=tag:Name,Values=${ENV}-${PROJECT}-bastion-host" "Name=instance-state-name,Values=running" --query "Reservations[0].Instances[0].InstanceId" --output text --region ${REGION})

# Fetch the RDS database endpoint address using its identifier
export RDS_ENDPOINT=$(aws rds describe-db-instances --db-instance-identifier ${ENV}-${PROJECT}-db --query "DBInstances[0].Endpoint.Address" --output text --region ${REGION})

# --- Validate Fetched Variables ---
if [[ -z "$BASTION_ID" || "$BASTION_ID" == "None" ]]; then
    echo "❌ Error: Failed to fetch Bastion Host ID. Check your AWS credentials and permissions."
elif [[ -z "$RDS_ENDPOINT" || "$RDS_ENDPOINT" == "None" ]]; then
    echo "❌ Error: Failed to fetch RDS Endpoint. Check your AWS credentials and permissions."
else
    echo "✅ Infrastructure details fetched successfully:"
    echo "   -> Bastion ID: $BASTION_ID"
    echo "   -> RDS Endpoint: $RDS_ENDPOINT"
fi
```

### Step 2: Fetch and Export Database Credentials

Run the following commands to securely fetch the database credentials from AWS Secrets Manager and export them as environment variables. This is useful for scripting and for use with `psql`.

```bash
# --- Fetch Credentials from AWS Secrets Manager ---
echo "🔐 Fetching database credentials..."
SECRET=$(aws secretsmanager get-secret-value --secret-id ${ENV}-${PROJECT}-database-credentials --region $REGION --query 'SecretString' --output text)

export DB_USER=$(echo $SECRET | jq -r '.username')
export DB_PASS=$(echo $SECRET | jq -r '.password')
export DB_NAME=$(echo $SECRET | jq -r '.dbname')
export PGPASSWORD=$DB_PASS

echo "✅ Database credentials fetched and exported."
```

### Step 3: Start the SSM Port Forwarding Session

This command starts the SSM tunnel, which securely forwards your local port to the private RDS database via the bastion host.

**This command will occupy your current terminal window.** You must keep it running while you need database access.

```bash
# --- Start the SSM Tunnel ---
echo "🚀 Starting SSM tunnel to the database..."
echo "   Local Port: $LOCAL_PORT -> RDS Port: 5432"
echo "   Keep this terminal open. Press Ctrl+C to close the tunnel."

aws ssm start-session \
    --target "$BASTION_ID" \
    --document-name AWS-StartPortForwardingSessionToRemoteHost \
    --parameters "{\"host\":[\"$RDS_ENDPOINT\"],\"portNumber\":[\"5432\"],\"localPortNumber\":[\"$LOCAL_PORT\"]}" \
    --region $REGION
```

### Step 4: Connect with a Database Client

With the SSM tunnel running in one terminal, **open a new terminal window** and use your preferred SQL client to connect.

**Connection Details:**
-   **Host:** `localhost`
-   **Port:** `5433` (or your value for `$LOCAL_PORT`)
-   **Database Name:** The value of `$DB_NAME` (`dev_tala_financial_db`)
-   **Username:** The value of `$DB_USER` (`adminuser`)
-   **Password:** The value of `$DB_PASS` (fetched in Step 2)

**Example using `psql`:**
```bash
psql -h localhost -p "$LOCAL_PORT" -U "$DB_USER" -d "$DB_NAME"
```

## 3. Schema Management

While raw `.sql` files exist in the `database/` directory for reference, the **single source of truth** for the database schema is the **SQLAlchemy ORM models**.

-   **Models Location:** `/src/common/models/`
-   **Schema Creation Script:** The `src/create_tables.py` script reads the SQLAlchemy models and creates the corresponding tables in the database.

**To make schema changes, you must modify the Python model files in `/src/common/models/`, not the `.sql` files.**

## 4. Database Initialization

To initialize a new database with the base schema, first ensure you have an active SSM tunnel (Steps 1-3). Then, in your **second terminal**, run the following `psql` command.

**Warning:** This is a destructive operation that will execute the `schema.sql` file. Use with caution.

```bash
# Ensure your SSM tunnel is running in another terminal first!
# This command applies the schema to the database.
psql -h localhost -p "$LOCAL_PORT" -U "$DB_USER" -d "$DB_NAME" -f "database/schema.sql"
```

## 5. DynamoDB Tables

The project uses two DynamoDB tables for non-relational data:

-   `dev-tala-financial-user-sessions`: Stores active user session data for the chatbot.
-   `dev-tala-financial-user-preferences`: Stores user-specific settings and preferences.

The schema and details for these tables are defined in `database/nosql_schemas.json`. Application logic interacts with these tables directly via the AWS SDK.

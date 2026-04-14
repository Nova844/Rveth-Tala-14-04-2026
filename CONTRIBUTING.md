# Contributing to the Tala Financial Assistant

This document outlines the development workflow and technical standards for all engineers contributing to the Tala Financial Assistant project at RVETH. The goal of these guidelines is to maintain a high-quality, secure, and maintainable codebase.

All team members are expected to adhere to the standards outlined in our [RVETH Engineering Code of Conduct](./CODE_OF_CONDUCT.md).

## Table of Contents

- [Development Workflow](#development-workflow)
  - [Branching Strategy](#branching-strategy)
  - [Pull Requests (PRs)](#pull-requests-prs)
  - [Commit Messages](#commit-messages)
- [Infrastructure (Terraform)](#infrastructure-terraform)
  - [Terraform Workflow](#terraform-workflow)
  - [State Management](#state-management)
- [Application Code (Python)](#application-code-python)
  - [Local Development Setup](#local-development-setup)
  - [Testing](#testing)
  - [Coding Style](#coding-style)

## Development Workflow

### Branching Strategy

We use a **Trunk-Based Development** model with short-lived feature branches.

-   **`main` Branch**: This is the trunk and our single source of truth. It must always be in a deployable state. Direct commits to `main` are prohibited.
-   **Feature Branches**: All new work (features, bug fixes, chores) must be done on a branch created from `main`.
    -   Branch names should be descriptive and follow the convention: `type/short-description`.
    -   **Examples**: `feat/user-onboarding-logic`, `fix/rds-connection-timeout`, `refactor/split-lambda-modules`.

These branches should be short-lived, ideally merged within a day or two to minimize merge conflicts and integrate work continuously.

### Pull Requests (PRs)

All code must be merged into the `main` branch via a Pull Request.

**Process:**

1.  Create your feature branch from the latest `main` and push your commits.
2.  Open a PR against the `main` branch. A "Draft" PR is encouraged while work is in progress.
3.  Ensure all automated CI checks (linting, testing) are passing.
4.  Assign at least one other team member as a reviewer.
5.  Once the PR is approved and all discussions are resolved, the author is responsible for **squashing and merging** their own PR to maintain a clean Git history.

**Format:**

PRs must follow a structured format. The title should adhere to the Conventional Commits standard, and the description must use the following template:

````markdown
### Summary
<!-- A brief, one-sentence description of what this PR does. -->

### Why is this change necessary?
<!-- Explain the problem you're solving. Link to the GitHub Issue or Jira ticket, e.g., "Fixes #123". -->

### What is the technical approach?
<!-- Describe the key changes made. -->

### How has this been tested?
<!-- Detail the steps taken to verify the changes. -->
- [ ] Unit tests added/updated
- [ ] Manually tested in the AWS Lambda console
- [ ] Tested end-to-end with `curl`
- [ ] Not applicable

### Terraform Plan
<!-- REQUIRED for any infrastructure changes. Paste the output of `terraform plan` here. -->
<details>
<summary>Click to view Terraform Plan</summary>

```
Plan: X to add, Y to change, Z to destroy.
```

</details>
````

### Commit Messages

We adhere to the [Conventional Commits](https://www.conventionalcommits.org/) specification. This creates an explicit and readable commit history.

**Format**: `<type>(<scope>): <subject>`

-   **type**: `feat`, `fix`, `chore`, `docs`, `style`, `refactor`, `test`.
-   **scope** (optional): The part of the codebase affected (e.g., `iam`, `db`, `user-service`, `twilio-handler`).

**Examples**:

-   `feat(user-service): Add find_user_by_phone function`
-   `fix(iam): Widen Bedrock model invocation permissions`
-   `docs(readme): Update local setup instructions`

## Infrastructure (Terraform)

Managing infrastructure changes requires discipline to prevent outages.

### Terraform Workflow

-   **`terraform plan` in PRs**: **This is mandatory.** The output of `terraform plan` must be pasted into the PR description template. This is the primary way reviewers can validate the impact of your infrastructure changes.
-   **Running `terraform apply`**:
    -   **Responsibility**: The author of the PR is responsible for running `terraform apply`.
    -   **Timing**: The `apply` should be run from their local, configured machine **immediately after** their PR is successfully merged into the `main` branch. This ensures the `main` branch's code always reflects the deployed infrastructure.

### State Management

We use a remote S3 backend for Terraform state to ensure collaboration and prevent state file conflicts.

-   **One-Time Setup**: A lead developer is responsible for provisioning the S3 bucket and DynamoDB table for state locking.
-   **Developer Onboarding**: When a new developer joins, they must:
    1.  Ensure their AWS CLI is configured with the correct permissions.
    2.  Uncomment the `backend "s3"` block in `terraform/main.tf`.
    3.  Run `terraform init`. Terraform will initialize the backend and pull the existing state from S3.

## Application Code (Python)

### Local Development Setup

1.  **Python Version**: Standardize on **Python 3.11**.
2.  **Virtual Environment**: Create and activate a Python virtual environment in the project root.
    ```bash
    python3.11 -m venv venv
    source venv/bin/activate
    ```
3.  **Install Dependencies**: Install all necessary Python packages.
    ```bash
    pip install -r src/action_group_handler/requirements.txt
    pip install -r src/twilio_handler/requirements.txt
    pip install python-dotenv # For managing the .env file
    ```
4.  **Database Setup (`.env` file)**:
    -   Retrieve the database credentials from AWS Secrets Manager.
    -   Create a `.env` file in the project's root directory (this is ignored by Git).
    -   Add the full database connection string to your `.env` file:
        ```
        DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST:PORT/DBNAME
        ```
5.  **VPC Tunneling**: To connect to the private RDS instance from your local machine, you must use a secure tunnel. The command to start the tunnel should be documented in the project's main `README.md`.

### Testing

-   **Policy**: All new features and bug fixes **must** include tests.
-   **Unit Tests**: Business logic should be unit-tested using `pytest`. AWS services should be mocked using a library like `moto`.
-   **Integration Tests**: For now, manual integration testing (e.g., invoking the Lambda in the AWS console) is acceptable and should be documented in the PR.

### Coding Style

To ensure consistency, we enforce a standardized code style.

-   **Formatter**: We use **`black`** as the code formatter.
-   **Linter**: We use **`ruff`** for linting to catch potential bugs.
-   **Enforcement**: Code style will be automatically checked by a CI pipeline on every PR. A pre-commit hook will also be implemented to format and lint code automatically before every commit.

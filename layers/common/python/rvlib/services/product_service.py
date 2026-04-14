from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Product, Business
from typing import List, Optional
import uuid
import random
import string

class ProductService:
    def __init__(self, session: Session):
        self.session = session

    def _generate_product_code(self, length=4) -> str:
        """Generate a random alphanumeric code."""
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choices(chars, k=length))

    def create_product(self, business_id: str, name: str, unit_price: float,
                       description: str = None, stock: int = 0, unit_cost: float = None,
                       category: str = None, tags: list = None, low_stock_threshold: int = 3) -> Product:
        """Create a new product with a unique product code."""
        # Check if product with same name exists for this business
        existing_name = self.session.query(Product).filter(
            Product.business_id == business_id,
            func.lower(Product.name) == func.lower(name)
        ).first()

        if existing_name:
            raise ValueError(f"Product with name '{name}' already exists for this business.")

        # Generate unique product code
        product_code = self._generate_product_code()

        # Simple collision check (could be improved with loop)
        while self.session.query(Product).filter(Product.business_id == business_id, Product.product_code == product_code).first():
            product_code = self._generate_product_code()

        new_product = Product(
            business_id=business_id,
            name=name,
            product_code=product_code,
            description=description,
            unit_price=unit_price,
            unit_cost=unit_cost,
            stock=stock,
            category=category,
            tags=tags,
            low_stock_threshold=low_stock_threshold,
            is_active=True
        )
        self.session.add(new_product)
        self.session.commit()
        return new_product

    def batch_create_products(self, business_id: str, products_data: List[dict]) -> dict:
        """
        Create multiple products efficiently.
        Returns dict with success products and errors.
        """
        created_products = []
        errors = []

        for p_data in products_data:
            try:
                # Use existing create_product to reuse validation and code generation logic
                product = self.create_product(
                    business_id=business_id,
                    name=p_data['name'],
                    unit_price=float(p_data['unit_price']),
                    description=p_data.get('description'),
                    stock=int(p_data.get('stock', 0)),
                    unit_cost=float(p_data['unit_cost']) if p_data.get('unit_cost') else None,
                    category=p_data.get('category'),
                    tags=p_data.get('tags', []),
                    low_stock_threshold=int(p_data.get('low_stock_threshold', 3))
                )
                created_products.append(product)
            except ValueError as e:
                errors.append(f"Failed to create '{p_data.get('name')}': {str(e)}")
            except Exception as e:
                errors.append(f"Error creating '{p_data.get('name')}': {str(e)}")
        
        return {
            "created": created_products,
            "errors": errors
        }

    def get_or_create_product(self, business_id: str, name: str, unit_price: float = 0.0,
                             unit_cost: float = None) -> Product:
        """Get existing product by name (case-insensitive) or create if doesn't exist."""
        clean_name = name.strip()
        product = self.session.query(Product).filter(
            Product.business_id == business_id,
            func.lower(Product.name) == func.lower(clean_name)
        ).first()

        if product:
            return product

        # Create new product with default values
        return self.create_product(
            business_id=business_id,
            name=clean_name,
            unit_price=unit_price,
            unit_cost=unit_cost
        )

    def update_product(self, product_id: str, name: str = None, unit_price: float = None,
                      description: str = None, stock: int = None, is_active: bool = None,
                      unit_cost: float = None, category: str = None, tags: list = None,
                      low_stock_threshold: int = None) -> Product:
        """Update product details."""
        product = self.session.query(Product).filter(Product.product_id == product_id).first()
        if not product:
            raise ValueError("Product not found.")

        if name is not None:
            product.name = name
        if unit_price is not None:
            product.unit_price = unit_price
        if unit_cost is not None:
            product.unit_cost = unit_cost
        if description is not None:
            product.description = description
        if stock is not None:
            product.stock = stock
        if category is not None:
            product.category = category
        if tags is not None:
            product.tags = tags
        if low_stock_threshold is not None:
            product.low_stock_threshold = low_stock_threshold
        if is_active is not None:
            product.is_active = is_active

        self.session.commit()
        return product

    def update_product_price(self, product_id: str, new_price: float) -> Product:
        """Update just the price of a product."""
        return self.update_product(product_id, unit_price=new_price)

    def delete_product(self, product_id: str) -> None:
        """Soft delete a product (set is_active=False) or hard delete."""
        # For now, let's just delete it to keep it simple, or soft delete?
        # User asked for "delete product".
        # Let's do hard delete as requested but usually soft is safer.
        # Given "stock" management, maybe soft delete is better?
        # I'll enable soft delete via update first, but let's implement hard delete here
        # and maybe expose soft delete as update.
        product = self.session.query(Product).filter(Product.product_id == product_id).first()
        if product:
            self.session.delete(product)
            self.session.commit()

    def get_products_by_business(self, business_id: str, search_query: str = None,
                                 category: str = None) -> List[Product]:
        """Get all products for a business with optional search and category filter."""
        query = self.session.query(Product).filter(
            Product.business_id == business_id,
            Product.is_active == True
        )

        if search_query:
            query = query.filter(Product.name.ilike(f"%{search_query}%"))

        if category:
            query = query.filter(Product.category == category)

        return query.order_by(Product.name).all()

    def deduct_stock(self, product_id: str, quantity: int) -> Product:
        """Deduct stock from a product. Returns updated product."""
        product = self.session.query(Product).filter(Product.product_id == product_id).first()
        if not product:
            raise ValueError("Product not found.")

        if product.stock < quantity:
            raise ValueError(f"Not enough stock for product '{product.name}'. Available: {product.stock}, Requested: {quantity}")

        product.stock -= quantity
        self.session.commit()
        return product

    def increase_stock(self, product_id: str, quantity: int, unit_cost: Optional[float] = None) -> Product:
        """Increase stock (for purchases). Optionally update unit_cost."""
        product = self.session.query(Product).filter(Product.product_id == product_id).first()
        if not product:
            raise ValueError("Product not found.")

        product.stock += quantity
        if unit_cost is not None:
            product.unit_cost = unit_cost

        self.session.commit()
        return product

    def get_low_stock_products(self, business_id: str) -> List[Product]:
        """Get products where stock < low_stock_threshold."""
        products = self.session.query(Product).filter(
            Product.business_id == business_id,
            Product.is_active == True,
            Product.stock < Product.low_stock_threshold
        ).all()
        return products

    def get_product(self, product_id: str) -> Optional[Product]:
        return self.session.query(Product).filter(Product.product_id == product_id).first()

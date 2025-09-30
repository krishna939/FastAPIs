from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from database import SessionLocal, engine
import databasemodels
from databasemodels import User, Product as ProductModel
from models import Product as ProductSchema, ProductOnlyField
from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user, get_current_admin
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    db = SessionLocal()
    existing_admin = db.query(User).filter(User.username == "admin").first()
    if not existing_admin:
        admin = User(
            username="admin",
            hashed_password=hash_password("admin123"),
            role="admin"
        )
        db.add(admin)
        db.commit()
        print("Admin user created -> username='admin', password='admin123'")
    db.close()
    yield
   

app = FastAPI(lifespan=lifespan)

    
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"]
)


databasemodels.Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.post("/register/")
def register(username: str, password: str, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already taken")

    new_user = User(
        username=username,
        hashed_password=hash_password(password),
        role="user"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User registered successfully", "user": new_user.username}

@app.post("/login/")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    access_token = create_access_token({"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/")
def root():
    return {"message": "FastAPI server is running!"}
@app.get("/products/", response_model=list[ProductSchema])
def get_all_products(db: Session = Depends(get_db), user=Depends(get_current_user)):
    products = db.query(ProductModel).all()
    return [ProductSchema.from_orm(p) for p in products]

@app.get("/products/{product_id}", response_model=ProductSchema)
def get_product_by_id(product_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductSchema.from_orm(product)

@app.post("/products/", response_model=ProductSchema)
def create_product(product: ProductSchema, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    db_product = ProductModel(**product.model_dump())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return ProductSchema.from_orm(db_product)

@app.patch("/products/{product_id}", response_model=ProductSchema)
def update_product(product_id: int, product: ProductOnlyField, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    db_product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    if product.name is not None:
        db_product.name = product.name
    if product.description is not None:
        db_product.description = product.description
    if product.price is not None:
        db_product.price = product.price
    if product.quantity is not None:
        db_product.quantity = product.quantity

    db.commit()
    db.refresh(db_product)
    return ProductSchema.from_orm(db_product)

@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    db_product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(db_product)
    db.commit()
    return {"message": "Product deleted successfully"}

from passlib.context import CryptContext

# Use pbkdf2_sha256 to avoid bcrypt backend/version issues and length limit
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a password."""
    # Optional: cap very long inputs for safety
    return pwd_context.hash(password[:1024])

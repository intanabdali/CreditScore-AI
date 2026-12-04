
from app.auth import hash_password, verify_password

# Original password
password = "MySecurePassword123"

# Generate password hash
hashed_password = hash_password(password)

print("Original Password:", password)
print("Hashed Password:", hashed_password)

# Verify correct password
if verify_password(password, hashed_password):
    print("Correct Password Verified Successfully!")
else:
    print("Password Verification Failed!")

# Verify incorrect password
if not verify_password("WrongPassword123", hashed_password):
    print("Incorrect Password Rejected Successfully!")

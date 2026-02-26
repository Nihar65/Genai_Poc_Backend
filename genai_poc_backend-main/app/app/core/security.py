import logging
import base64

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.user import Users 

_logger = logging.getLogger(__name__)


class Authentication:

    email = HTTPBearer()
    # ticket_token = HTTPBearer()
    aes_key = b"rck@emergingfive"
    aes_iv = b"RichardFeynman15"

    def encrypt(self, value: str) -> str:
        """Encrypts a plain string using AES/CBC/PKCS5Padding → Base64 → Hex."""
        try:
            cipher = AES.new(self.aes_key, AES.MODE_CBC, self.aes_iv)
            ct_bytes = cipher.encrypt(pad(value.encode('utf-8'), AES.block_size))
            base64_encoded = base64.b64encode(ct_bytes).decode('utf-8')
            return self.ascii_to_hex(base64_encoded)
        except Exception as e:
            _logger.error("Encryption failed: %s", e)
            raise ValueError("Encryption error")

    def decrypt(self, encrypted_token: str) -> str:
        """Decrypts a Hex → Base64 → AES string."""
        try:
            ascii_str = self.hex_to_ascii(encrypted_token)
            ct = base64.b64decode(ascii_str)
            cipher = AES.new(self.aes_key, AES.MODE_CBC, self.aes_iv)
            pt = unpad(cipher.decrypt(ct), AES.block_size)
            return pt.decode('utf-8')
        except Exception as e:
            _logger.error("Decryption failed: %s", e)
            raise ValueError("Invalid encrypted token format")
    def get_super_user(self, user_role):
        def dependency(
            db: Session = Depends(get_db),
            email: HTTPAuthorizationCredentials = Depends(self.email)          
        ):
            # encrypted_token = token.credentials
            # try:
            #     decrypted_value = self.decrypt(encrypted_token)
            #     user_id = int(decrypted_value)
            # except ValueError as e:
            #     _logger.error("Token decryption failed: %s", e)
            #     raise HTTPException(status_code=403, detail="Invalid or expired token")
            user = db.query(Users).filter(Users.email == email.credentials).first()
            if not user:
                _logger.warning("User not found for email: %s", email)
                raise HTTPException(status_code=404, detail="User not found")
            if user.user_type_id in user_role:
                _logger.info("Access granted. Allowed roles: %s, User role: %s, User ID: %s",
                             user_role, user.company_id, user.id)
                return user

            _logger.warning("Forbidden user attempted access. User ID: %s", user.id)
            raise HTTPException(status_code=403, detail="Forbidden: You do not have permission to perform this action.")
        return dependency
    def ascii_to_hex(self, s: str) -> str:
        return ''.join(format(ord(c), '02x') for c in s)

    def hex_to_ascii(self, hex_str: str) -> str:
        return bytes.fromhex(hex_str).decode('utf-8')
    
authentication=Authentication()
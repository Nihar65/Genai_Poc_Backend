from base64 import b64encode, b64decode
 
from Crypto.Cipher import AES
 
from Crypto.Util.Padding import pad, unpad

def ascii_to_hex(s):
 
    return ''.join(format(ord(c), '02x') for c in s)

def hex_to_ascii(h):
 
    return ''.join(chr(int(h[i:i+2], 16)) for i in range(0, len(h), 2))

key = b"rck@emergingfive"  # 16-byte key
 
iv = b"RichardFeynman15"   # 16-byte IV

def encrypt(value):
 
    cipher = AES.new(key, AES.MODE_CBC, iv)
 
    ct_bytes = cipher.encrypt(pad(value.encode('utf-8'), AES.block_size))
 
    base64_encoded = b64encode(ct_bytes).decode('utf-8')
 
    return ascii_to_hex(base64_encoded)

def decrypt(encrypted_hex):
 
    ascii_str = hex_to_ascii(encrypted_hex)
 
    ct = b64decode(ascii_str)
 
    cipher = AES.new(key, AES.MODE_CBC, iv)
 
    pt = unpad(cipher.decrypt(ct), AES.block_size)
 
    return pt.decode('utf-8')

# Test
 
# print(encrypt("1"))

# Example output (for decrypt)
 
# print(decrypt("your_hex_here"))
 
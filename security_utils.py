from Crypto.Cipher import AES
import base64
import os

# MUST be 32 bytes for AES-256
SECRET_KEY = b'0123456789ABCDEF0123456789ABCDEF'





def pad(s):
    pad_len = 16 - (len(s) % 16)
    return s + chr(pad_len) * pad_len

def unpad(s):
    return s[:-ord(s[-1])]

def encrypt(text):
    text = pad(text)
    iv = os.urandom(16)
    cipher = AES.new(SECRET_KEY, AES.MODE_CBC, iv)
    encrypted = cipher.encrypt(text.encode())
    return base64.b64encode(iv + encrypted).decode()

def decrypt(enc_text):
    raw = base64.b64decode(enc_text)
    iv = raw[:16]
    cipher = AES.new(SECRET_KEY, AES.MODE_CBC, iv)
    decrypted = cipher.decrypt(raw[16:])
    return unpad(decrypted.decode())

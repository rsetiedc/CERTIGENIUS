import os
from dotenv import load_dotenv

load_dotenv(override=True)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")

    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "uploads")
    CERTIFICATE_FOLDER = os.getenv("CERTIFICATE_FOLDER", "generated_certificates")

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///certgen.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

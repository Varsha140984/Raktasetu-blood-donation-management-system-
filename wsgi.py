"""WSGI entry point for production servers such as Gunicorn on AWS EC2."""

from app import app

if __name__ == "__main__":
    app.run()

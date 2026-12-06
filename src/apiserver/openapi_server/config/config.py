"""Application and ORM setup.

The Connexion app and SQLAlchemy/Marshmallow instances are created at import
(the models depend on them), but **no database connection is opened at import
time**. Database/table creation happens in :func:`init_db`, called at startup.
SQL echo is disabled so query data is not logged in production.
"""
import os

import connexion
from flask_marshmallow import Marshmallow
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL

connexion_app = connexion.FlaskApp(__name__, specification_dir='../openapi/')
app = connexion_app.app


def _database_uri():
    return URL.create(
        "mysql+pymysql",
        username=os.environ.get("db_user", "root"),
        password=os.environ.get("db_root_password", ""),
        host=os.environ.get("db_host", "localhost"),
        database=os.environ.get("db_name", "instancedb"),
    )


app.config['SQLALCHEMY_ECHO'] = False
app.config['SQLALCHEMY_DATABASE_URI'] = _database_uri()
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
ma = Marshmallow(app)


def init_db():
    """Create the database and tables if absent (called at startup)."""
    from sqlalchemy_utils import create_database, database_exists
    uri = app.config['SQLALCHEMY_DATABASE_URI']
    if not database_exists(uri):
        create_database(uri)
    with app.app_context():
        from openapi_server.models.instance import Instance  # noqa: F401
        from openapi_server.models.instance_type import InstanceType  # noqa: F401
        db.create_all()

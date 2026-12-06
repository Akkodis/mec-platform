"""Instance-type CRUD (local edge database, Flask-SQLAlchemy + Marshmallow)."""
import logging

from sqlalchemy.exc import IntegrityError, NoResultFound

from openapi_server.config.config import db
from openapi_server.models.instance_type import InstanceType, InstanceTypeSchema  # noqa: E501

logger = logging.getLogger(__name__)


def post_type(payload):  # noqa: E501
    """Add a new instance type."""
    try:
        schema = InstanceTypeSchema()
        new_type = schema.load(payload)
        db.session.add(new_type)
        db.session.commit()
        return schema.dump(new_type), 200
    except IntegrityError:
        db.session.rollback()
        return "The instance type already exists", 409


def get_types():  # noqa: E501
    """Get instance types."""
    return InstanceTypeSchema(many=True).dump(InstanceType.query.all()), 200


def get_type(type_id):  # noqa: E501
    """Get an instance type."""
    try:
        type_ = InstanceType.query.filter(InstanceType.type_id == type_id).one()
        return InstanceTypeSchema().dump(type_), 200
    except NoResultFound:
        return "Instance type not found", 404


def patch_type(payload, type_id):  # noqa: E501
    """Update an instance type."""
    try:
        old_type = InstanceType.query.filter(InstanceType.type_id == type_id).one()
        schema = InstanceTypeSchema()
        new_type = schema.load(payload)
        new_type.type_id = old_type.type_id
        db.session.merge(new_type)
        db.session.commit()
        return schema.dump(new_type), 200
    except NoResultFound:
        return "Instance type not found", 404


def delete_type(type_id):  # noqa: E501
    """Delete an instance type."""
    try:
        type_ = InstanceType.query.filter(InstanceType.type_id == type_id).one()
        db.session.delete(type_)
        db.session.commit()
        return "Instance type successfully deleted", 200
    except NoResultFound:
        return "Instance type not found", 404

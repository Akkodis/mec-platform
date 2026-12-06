# coding: utf-8

from openapi_server.config.config import db, ma
from datetime import datetime

class Instance(db.Model):
    __tablename__ = "instance"
    instance_id = db.Column(db.String(255), primary_key=True)
    instance_date = db.Column(db.DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    instance_type = db.Column(db.String(255), db.ForeignKey("type.type_name"))
    instance_reference = db.Column(db.String(255))
    datatype = db.Column(db.String(255))
    username = db.Column(db.String(255))

class InstanceSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Instance
        load_instance = True
        include_fk = True
        sqla_session = db.session

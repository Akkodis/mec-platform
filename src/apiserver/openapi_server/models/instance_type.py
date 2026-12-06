# coding: utf-8

from openapi_server.config.config import db, ma

class InstanceType(db.Model):
    __tablename__ = "type"
    type_id = db.Column(db.Integer, primary_key=True)
    type_name = db.Column(db.String(255), unique=True)
    cpu = db.Column(db.Integer)
    memory = db.Column(db.Integer)
    gpu = db.Column(db.Boolean)

class InstanceTypeSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = InstanceType
        load_instance = True
        sqla_session = db.session

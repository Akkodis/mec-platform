import logging

try:
    from flask_testing import TestCase
except ImportError:  # optional test dependency; keep package importable offline
    import unittest
    TestCase = unittest.TestCase


class BaseTestCase(TestCase):

    def create_app(self):
        import connexion
        logging.getLogger('connexion.operation').setLevel('ERROR')
        app = connexion.FlaskApp(__name__, specification_dir='../openapi/')
        app.add_api('edgeinstance.yaml',
                    arguments={'title': 'Edge Instance API'},
                    pythonic_params=True)
        return app.app

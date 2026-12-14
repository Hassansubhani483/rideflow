"""Smoke-test public routes without connecting to an external database."""
import importlib.util, os, unittest
from pathlib import Path
os.environ.setdefault('FLASK_SECRET_KEY','test-only-not-a-production-key')
os.environ.setdefault('DB_PASSWORD','test-only')
spec=importlib.util.spec_from_file_location('rideflow',Path(__file__).resolve().parents[1]/'src'/'app.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class Routes(unittest.TestCase):
 def test_login_page(self):
  with module.app.test_client() as client:self.assertEqual(client.get('/login').status_code,200)
 def test_dashboard_requires_login(self):
  with module.app.test_client() as client:self.assertEqual(client.get('/dashboard').status_code,302)
if __name__=='__main__':unittest.main()

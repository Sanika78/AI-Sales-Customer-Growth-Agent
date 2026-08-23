import os
os.environ["DATABASE_URL"]="sqlite:///./test_growthpilot.db"
from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def test_health(): assert client.get('/api/health').status_code==200
def test_login(): assert client.post('/api/auth/login',json={'email':'demo@growthpilot.ai','password':'demo123'}).status_code==200
def test_customers_prediction_recommendations():
    customers=client.get('/api/customers?limit=1').json(); assert customers
    cid=customers[0]['customer_id']
    assert 'churn_probability' in client.get(f'/api/customers/{cid}/prediction').json()
    assert len(client.get(f'/api/customers/{cid}/recommendations').json())>0
def test_agent_and_campaign():
    cid=client.get('/api/customers?limit=1').json()[0]['customer_id']
    assert 'recommended_action' in client.post(f'/api/actions/generate/{cid}').json()
    assert client.post('/api/campaigns',json={'name':'Test','audience_rule':'risk > 70','offer':'10% OFF','category':'Fitness'}).status_code==200

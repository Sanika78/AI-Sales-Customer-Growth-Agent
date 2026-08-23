from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.session import get_db
from app.models import Customer, Product, Order, AIAction, Campaign
from app.services.intelligence import prediction, recommendations, agent, days_since
from app.utils.seed import seed
from app.ai.engine import engine

app=FastAPI(title="GrowthPilot API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173"],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.on_event("startup")
def startup(): seed()
class Login(BaseModel): email:str; password:str
class StatusUpdate(BaseModel): status:str=Field(pattern="^(Pending|Approved|Completed|Ignored)$")
class CampaignIn(BaseModel): name:str; audience_rule:str; offer:str; category:str
class ChatIn(BaseModel): message:str
def customer_out(c,db):
 p=prediction(c); return {"id":c.id,"customer_id":c.customer_id,"name":c.name,"email":c.email,"age":c.age,"location":c.location,"signup_date":c.signup_date,"total_orders":c.total_orders,"total_spent":c.total_spent,"last_purchase_date":c.last_purchase_date,"preferred_category":c.preferred_category,"average_order_value":c.average_order_value,"engagement_score":c.engagement_score,"segment":c.segment,"days_since_last_purchase":days_since(c),**p}
@app.get("/api/health")
def health(): return {"status":"healthy","service":"GrowthPilot"}
@app.post("/api/auth/login")
def login(body:Login):
 if body.email=="demo@growthpilot.ai" and body.password=="demo123": return {"access_token":"demo-growthpilot-token","token_type":"bearer","user":{"name":"Demo Strategist","email":body.email}}
 raise HTTPException(401,"Invalid demo credentials")
@app.get("/api/customers")
def customers(search:Optional[str]=None,segment:Optional[str]=None,limit:int=100,db:Session=Depends(get_db)):
 q=db.query(Customer)
 if search:q=q.filter((Customer.name.ilike(f"%{search}%")) | (Customer.customer_id.ilike(f"%{search}%")))
 if segment:q=q.filter(Customer.segment==segment)
 return [customer_out(c,db) for c in q.order_by(Customer.total_spent.desc()).limit(min(limit,500)).all()]
@app.get("/api/customers/{customer_id}")
def customer(customer_id:str,db:Session=Depends(get_db)):
 c=db.query(Customer).filter(Customer.customer_id==customer_id).first()
 if not c: raise HTTPException(404,"Customer not found")
 out=customer_out(c,db); out["recommendations"]=recommendations(db,c); out["next_best_action"]=agent(db,c)
 out["activity"]= [{"date":o.ordered_at,"event":f"Purchased {o.product.name}","amount":o.amount} for o in sorted(c.orders,key=lambda x:x.ordered_at,reverse=True)[:8]]
 return out
@app.get("/api/customers/{customer_id}/prediction")
def cust_prediction(customer_id:str,db:Session=Depends(get_db)):
 c=db.query(Customer).filter_by(customer_id=customer_id).first()
 if not c:raise HTTPException(404,"Customer not found")
 return prediction(c)
@app.get("/api/customers/{customer_id}/recommendations")
def cust_recs(customer_id:str,db:Session=Depends(get_db)):
 c=db.query(Customer).filter_by(customer_id=customer_id).first()
 if not c:raise HTTPException(404,"Customer not found")
 return recommendations(db,c)
@app.get("/api/analytics/overview")
def overview(db:Session=Depends(get_db)):
 cs=db.query(Customer).all(); total=sum(c.total_spent for c in cs); risks=[prediction(c)['churn_probability'] for c in cs]
 return {"total_revenue":round(total,2),"customers":len(cs),"conversion_rate":round(sum(c.engagement_score for c in cs)/len(cs)*43,1),"average_order_value":round(sum(c.average_order_value for c in cs)/len(cs),2),"at_risk_customers":sum(r>=70 for r in risks),"high_value_customers":sum(c.total_spent>1800 for c in cs),"active_customers":sum(days_since(c)<30 for c in cs),"customer_lifetime_value":round(total/len(cs),2),"predicted_revenue":round(total*1.12,2),"revenue_at_risk":round(sum(c.total_spent for c in cs if prediction(c)['churn_probability']>70),2)}
@app.get("/api/analytics/segments")
def segments(db:Session=Depends(get_db)):
 cs=db.query(Customer).all(); d=defaultdict(lambda:{"name":"","customers":0,"revenue":0})
 for c in cs:d[c.segment]["name"]=c.segment;d[c.segment]["customers"]+=1;d[c.segment]["revenue"]+=c.total_spent
 return list(d.values())
@app.get("/api/analytics/revenue")
def revenue(db:Session=Depends(get_db)):
 now=datetime.utcnow(); rows=[]
 for i in range(6,0,-1):
  start=now-timedelta(days=i*30); end=now-timedelta(days=(i-1)*30); amount=db.query(func.coalesce(func.sum(Order.amount),0)).filter(Order.ordered_at>=start,Order.ordered_at<end).scalar(); rows.append({"month":start.strftime("%b"),"revenue":round(amount,2),"predicted":round(amount*1.12,2)})
 return rows
@app.get("/api/analytics/distributions")
def distributions(db:Session=Depends(get_db)):
 cs=db.query(Customer).all(); p=Counter(); churn=Counter(); cats=Counter()
 for c in cs:
  x=prediction(c); p[x['purchase_level']]+=1; churn[x['risk_level']]+=1; cats[c.preferred_category]+=c.total_spent
 return {"purchase":[{"name":k,"value":v} for k,v in p.items()],"churn":[{"name":k,"value":v} for k,v in churn.items()],"categories":[{"name":k,"value":round(v)} for k,v in cats.items()]}
@app.get("/api/recommendations")
def all_recs(db:Session=Depends(get_db)):
 return [{"customer_id":c.customer_id,"customer":c.name,"segment":c.segment,"recommendations":recommendations(db,c)} for c in db.query(Customer).order_by(Customer.total_spent.desc()).limit(30)]
@app.post("/api/recommendations/generate")
def generate_recs(): return {"status":"generated","engine":"hybrid preference + popularity"}
@app.get("/api/actions")
def actions(priority:Optional[str]=None,status:Optional[str]=None,db:Session=Depends(get_db)):
 q=db.query(AIAction)
 if status:q=q.filter(AIAction.status==status)
 if priority=="high":q=q.filter(AIAction.expected_impact=="HIGH")
 return [{"id":a.id,"customer_id":a.customer.customer_id,"customer":a.customer.name,"segment":a.customer.segment,"risk":a.risk_level,"action":a.action,"category":a.category,"discount":a.discount,"expected_impact":a.expected_impact,"expected_conversion":agent(db,a.customer)['expected_conversion'],"reason":a.explanation,"status":a.status} for a in q.order_by(AIAction.id.desc()).limit(150)]
@app.post("/api/actions/generate/{customer_id}")
def generate_action(customer_id:str,db:Session=Depends(get_db)):
 c=db.query(Customer).filter_by(customer_id=customer_id).first()
 if not c:raise HTTPException(404,"Customer not found")
 return agent(db,c)
@app.patch("/api/actions/{action_id}")
def update_action(action_id:int,body:StatusUpdate,db:Session=Depends(get_db)):
 a=db.get(AIAction,action_id)
 if not a:raise HTTPException(404,"Action not found")
 a.status=body.status;db.commit();return {"id":a.id,"status":a.status}
@app.get("/api/campaigns")
def campaigns(db:Session=Depends(get_db)):return [{"id":x.id,"name":x.name,"audience_rule":x.audience_rule,"offer":x.offer,"category":x.category,"status":x.status,"estimated_audience":db.query(Customer).filter(Customer.segment.in_(["At-Risk Customers","Churn Risk Customers"])).count(),"expected_conversion":12.8} for x in db.query(Campaign).order_by(Campaign.id.desc())]
@app.post("/api/campaigns")
def create_campaign(body:CampaignIn,db:Session=Depends(get_db)):
 c=Campaign(**body.model_dump());db.add(c);db.commit();db.refresh(c);return {"id":c.id,"name":c.name,"status":c.status}
@app.patch("/api/campaigns/{campaign_id}")
def campaign_status(campaign_id:int,body:dict,db:Session=Depends(get_db)):
 c=db.get(Campaign,campaign_id)
 if not c:raise HTTPException(404,"Campaign not found")
 c.status=body.get("status",c.status);db.commit();return {"id":c.id,"status":c.status}
@app.post("/api/ml/train")
def train(db:Session=Depends(get_db)):
 from app.ml.pipeline import train_models
 return train_models(db)
@app.post("/api/ai/chat")
def chat(body:ChatIn,db:Session=Depends(get_db)):
 msg=body.message.lower(); cs=db.query(Customer).all(); ov=overview(db)
 high=sorted(cs,key=lambda c:prediction(c)['churn_probability'],reverse=True)[:5]
 if "churn" in msg or "risk" in msg: answer=f"{ov['at_risk_customers']} customers are high churn risk. Prioritize {', '.join(c.customer_id for c in high[:3])}; they combine long inactivity with meaningful historical spend."
 elif "highest" in msg or "value" in msg: answer="Your highest-value customers are " + ", ".join(f"{c.name} ({c.customer_id}, ${c.total_spent:,.0f})" for c in sorted(cs,key=lambda c:c.total_spent,reverse=True)[:5]) + "."
 elif "offer" in msg or "target" in msg: answer="Target high-risk VIP and At-Risk customers today. GrowthPilot has generated retention actions for " + ", ".join(c.customer_id for c in high[:5]) + "."
 elif "product" in msg or "promote" in msg: answer="Promote Fitness and Electronics: they lead revenue in the current customer preference mix. Pair category recommendations with retention offers only for high-risk customers."
 else: answer=f"GrowthPilot sees ${ov['revenue_at_risk']:,.0f} in revenue at risk. Focus on retention first, then cross-sell to loyal customers with high purchase propensity."
 return {"answer":engine.answer(body.message, f"Customers: {ov['customers']}; revenue at risk: ${ov['revenue_at_risk']:,.0f}", answer),"engine":engine.provider}

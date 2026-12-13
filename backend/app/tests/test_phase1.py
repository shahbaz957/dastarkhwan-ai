import os
os.environ.setdefault('DATABASE_URL', 'sqlite://')
from datetime import date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.agent.confirm import is_explicit_confirmation, confirm_node
from app.agent.order_node import quantity_before
from app.models import IngredientModel, MenuItemModel, InventoryBlockModel
from app.ops.inventory import refresh_expiry_alerts

def test_confirmation():
    for msg in ['Yes, confirm order', 'آرڈر کنفرم کر دو', 'یس کنفرم آرڈر']:
        assert is_explicit_confirmation(msg)
    for msg in ["don't confirm", 'not okay', 'جی', 'confirm and add naan']:
        assert not is_explicit_confirmation(msg)
    assert not confirm_node({'reply_text':'yes','cart':{'items':[]}})['needs_confirmation']

def test_quantities():
    for text, qty in [('aur char ',4),('اور چار ',4),('three ',3),('۴ ',4),('person 2 ',1),('',1)]:
        assert quantity_before(text)==qty

def test_inventory_refresh():
    engine=create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, autoflush=False)() as db:
        today=date.today()
        ingredient=IngredientModel(ingredient_id='yogurt',name='Yogurt',unit='kg',stock=6,low_threshold=2,expiry_date=(today-timedelta(days=1)).isoformat())
        dish=MenuItemModel(id='test',name='Test',price=100,category='main',available=True,prep_time_minutes=5,recipe=[{'ingredient_id':'yogurt','qty':1}])
        db.add_all([ingredient,dish]); db.commit()
        refresh_expiry_alerts(db,today=today); db.commit()
        refresh_expiry_alerts(db,today=today); db.commit()
        assert db.query(InventoryBlockModel).count()==1
        assert not dish.available
        ingredient.expiry_date=(today+timedelta(days=5)).isoformat(); db.commit()
        refresh_expiry_alerts(db,today=today); db.commit()
        assert db.query(InventoryBlockModel).count()==0
        assert dish.available
        dish.available=False; db.commit()
        refresh_expiry_alerts(db,today=today); db.commit()
        assert not dish.available

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

class RestockingAnalysisRequest(BaseModel):
    budget: float
    warehouse: Optional[str] = None
    category: Optional[str] = None
    max_items: Optional[int] = 50

class RestockingRecommendation(BaseModel):
    item_id: str
    sku: str
    item_name: str
    category: str
    warehouse: str
    current_stock: int
    reorder_point: int
    suggested_quantity: int
    unit_cost: float
    total_cost: float
    priority_score: float
    priority_tier: str
    reasoning: List[str]
    demand_forecast: Optional[int] = None
    backlog_shortage: Optional[int] = None
    roi_estimate: float

class BulkPurchaseOrderRequest(BaseModel):
    recommendations: List[str]
    notes: Optional[str] = None
    expected_delivery_date: str

# Helper functions for restocking
def calculate_priority_score(item, demand_data, backlog_data):
    """Calculate priority score (0-100) and reasoning list"""
    score = 0.0
    reasoning = []

    # Criticality (40 points)
    if item['quantity_on_hand'] <= item['reorder_point']:
        score += 40
        reasoning.append("Below reorder point")
    elif item['quantity_on_hand'] <= item['reorder_point'] * 1.5:
        score += 20
        reasoning.append("Low stock level")

    # Demand Impact (30 points)
    demand = next((d for d in demand_data if d['item_sku'] == item['sku']), None)
    if demand:
        if demand['trend'] == 'increasing':
            growth = (demand['forecasted_demand'] - demand['current_demand']) / max(demand['current_demand'], 1)
            score += min(30, growth * 30)
            reasoning.append(f"Increasing demand: {demand['forecasted_demand']} forecasted")
        elif demand['trend'] == 'stable':
            score += 10

    # Backlog Impact (20 points)
    backlog = [b for b in backlog_data if b['item_sku'] == item['sku']]
    if backlog:
        total_shortage = sum(b['quantity_needed'] - b['quantity_available'] for b in backlog)
        avg_delay = sum(b['days_delayed'] for b in backlog) / len(backlog)
        backlog_score = min(20, (avg_delay / 30) * 10 + (total_shortage / 1000) * 10)
        score += backlog_score
        reasoning.append(f"Backlog shortage: {total_shortage} units, {int(avg_delay)} days delayed")

    # Stock Health (10 points)
    stock_ratio = item['quantity_on_hand'] / max(item['reorder_point'], 1)
    if stock_ratio < 1.5:
        score += max(0, 10 * (1.5 - stock_ratio))

    return score, reasoning

def calculate_restock_quantity(item, demand_data, backlog_data, priority_tier):
    """Calculate suggested quantity based on tier"""
    if priority_tier == "critical":
        target = int(item['reorder_point'] * 1.5)
        backlog_shortage = sum(b['quantity_needed'] - b['quantity_available']
                              for b in backlog_data if b['item_sku'] == item['sku'])
        return max(0, target - item['quantity_on_hand'] + backlog_shortage)

    elif priority_tier == "high_demand":
        demand = next((d for d in demand_data if d['item_sku'] == item['sku']), None)
        if demand:
            return max(0, demand['forecasted_demand'] - item['quantity_on_hand'])
        return 0

    elif priority_tier == "backlog":
        backlog_shortage = sum(b['quantity_needed'] - b['quantity_available']
                              for b in backlog_data if b['item_sku'] == item['sku'])
        return int(backlog_shortage * 1.2)

    else:  # preventive
        target = int(item['reorder_point'] * 1.2)
        return max(0, target - item['quantity_on_hand'])

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

@app.post("/api/restocking/analyze")
def analyze_restocking(request: RestockingAnalysisRequest):
    """Analyze inventory and provide budget-optimized restocking recommendations"""
    # Filter inventory based on parameters
    filtered_inventory = apply_filters(inventory_items, request.warehouse, request.category)

    # Calculate priority scores for all items
    recommendations_data = []
    for item in filtered_inventory:
        score, reasoning = calculate_priority_score(item, demand_forecasts, backlog_items)

        # Determine tier
        if item['quantity_on_hand'] <= item['reorder_point']:
            tier = "critical"
        elif any(d['item_sku'] == item['sku'] and d['trend'] == 'increasing' for d in demand_forecasts):
            tier = "high_demand"
        elif any(b['item_sku'] == item['sku'] for b in backlog_items):
            tier = "backlog"
        elif item['quantity_on_hand'] <= item['reorder_point'] * 1.5:
            tier = "preventive"
        else:
            continue  # Skip items that don't need restocking

        quantity = calculate_restock_quantity(item, demand_forecasts, backlog_items, tier)
        if quantity <= 0:
            continue

        recommendations_data.append({
            "item": item,
            "score": score,
            "tier": tier,
            "quantity": min(quantity, 10000),  # Cap at 10,000 units
            "cost": quantity * item['unit_cost'],
            "reasoning": reasoning,
            "cost_efficiency": score / (item['unit_cost'] * quantity) if quantity > 0 else 0
        })

    # Sort by tier priority and cost efficiency
    tier_order = {"critical": 0, "high_demand": 1, "backlog": 2, "preventive": 3}
    recommendations_data.sort(key=lambda x: (tier_order[x['tier']], -x['cost_efficiency']))

    # Allocate budget with tier-based distribution
    budget_allocation = {
        "critical": request.budget * 0.6,
        "high_demand": request.budget * 0.25,
        "backlog": request.budget * 0.1,
        "preventive": request.budget * 0.05
    }

    allocated = {tier: 0.0 for tier in budget_allocation.keys()}
    final_recommendations = []

    for rec in recommendations_data:
        tier = rec['tier']
        if allocated[tier] + rec['cost'] <= budget_allocation[tier]:
            allocated[tier] += rec['cost']
            final_recommendations.append(rec)
        elif len(final_recommendations) < request.max_items:
            # Try to use remaining budget from other tiers
            total_allocated = sum(allocated.values())
            if total_allocated + rec['cost'] <= request.budget:
                allocated[tier] += rec['cost']
                final_recommendations.append(rec)

    # Build response
    recommendations = []
    for rec in final_recommendations[:request.max_items]:
        item = rec['item']
        demand = next((d for d in demand_forecasts if d['item_sku'] == item['sku']), None)
        backlog_shortage = sum(b['quantity_needed'] - b['quantity_available']
                              for b in backlog_items if b['item_sku'] == item['sku'])

        recommendations.append({
            "item_id": item['id'],
            "sku": item['sku'],
            "item_name": item['name'],
            "category": item['category'],
            "warehouse": item['warehouse'],
            "current_stock": item['quantity_on_hand'],
            "reorder_point": item['reorder_point'],
            "suggested_quantity": rec['quantity'],
            "unit_cost": item['unit_cost'],
            "total_cost": round(rec['cost'], 2),
            "priority_score": round(rec['score'], 2),
            "priority_tier": rec['tier'],
            "reasoning": rec['reasoning'],
            "demand_forecast": demand['forecasted_demand'] if demand else None,
            "backlog_shortage": backlog_shortage if backlog_shortage > 0 else None,
            "roi_estimate": round(rec['score'] * 100, 2)
        })

    total_cost = sum(r['total_cost'] for r in recommendations)

    # Calculate coverage metrics
    items_below_reorder_before = len([i for i in filtered_inventory if i['quantity_on_hand'] <= i['reorder_point']])
    items_below_reorder_after = len([i for i in filtered_inventory
                                     if i['quantity_on_hand'] <= i['reorder_point']
                                     and i['id'] not in [r['item_id'] for r in recommendations]])

    return {
        "recommendations": recommendations,
        "budget_summary": {
            "total_budget": request.budget,
            "allocated": {k: round(v, 2) for k, v in allocated.items()},
            "remaining": round(request.budget - total_cost, 2),
            "utilization_percentage": round((total_cost / request.budget) * 100, 2) if request.budget > 0 else 0
        },
        "total_estimated_cost": round(total_cost, 2),
        "budget_remaining": round(request.budget - total_cost, 2),
        "items_analyzed": len(filtered_inventory),
        "items_recommended": len(recommendations),
        "coverage_metrics": {
            "items_below_reorder": {
                "before": items_below_reorder_before,
                "after": items_below_reorder_after
            },
            "backlog_items_addressed": len([r for r in recommendations if r['backlog_shortage']]),
            "forecasted_demand_covered": {
                "percentage": round((len([r for r in recommendations if r['demand_forecast']]) /
                                    max(len(demand_forecasts), 1)) * 100, 1),
                "items": len([r for r in recommendations if r['demand_forecast']])
            },
            "estimated_stockout_prevention": len([r for r in recommendations if r['priority_tier'] == 'critical'])
        }
    }

@app.post("/api/restocking/purchase-orders")
def create_bulk_purchase_orders(request: BulkPurchaseOrderRequest):
    """Create purchase orders for approved recommendations"""
    created_orders = []
    errors = []
    total_cost = 0.0

    for item_id in request.recommendations:
        try:
            item = next((i for i in inventory_items if i['id'] == item_id), None)
            if not item:
                errors.append({"item_id": item_id, "error": "Item not found"})
                continue

            # Create purchase order
            po_id = f"PO-REST-{len(purchase_orders) + len(created_orders) + 1:04d}"

            # Calculate quantity (simplified - would normally come from recommendation)
            target_qty = max(0, int(item['reorder_point'] * 1.5) - item['quantity_on_hand'])

            purchase_order = {
                "id": po_id,
                "backlog_item_id": "",
                "item_sku": item['sku'],
                "item_name": item['name'],
                "supplier_name": "Auto-Restocking System",
                "quantity": target_qty,
                "unit_cost": item['unit_cost'],
                "expected_delivery_date": request.expected_delivery_date,
                "status": "Pending",
                "created_date": "2025-09-30T00:00:00",
                "notes": request.notes or f"Budget-based restocking for {item['sku']}"
            }

            purchase_orders.append(purchase_order)
            created_orders.append(purchase_order)
            total_cost += purchase_order['unit_cost'] * purchase_order['quantity']

        except Exception as e:
            errors.append({"item_id": item_id, "error": str(e)})

    return {
        "purchase_orders": created_orders,
        "total_cost": round(total_cost, 2),
        "total_items": len(request.recommendations),
        "created_count": len(created_orders),
        "errors": errors
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)

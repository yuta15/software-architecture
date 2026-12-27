from fastapi import APIRouter, Request

from src.business import Business
import src.presentation.models as models
import src.business.models as business_models


router = APIRouter()


@router.get("/products")
def list_products(request:Request) -> models.ListProductsResponse:
    business = Business(engine=request.app.state.engine)
    products = business.list_products()
    products_count = len(products)
    return models.ListProductsResponse(**{
        "metadata":{
            "products_count": products_count
        },
        "products": [
            {
                "product_id": product.product_id,
                "product_name": product.product_name,
                "amount": product.amount
            } for product in products
        ]
    })


@router.post("/orders", status_code=202)
def create_order(request:Request, body:models.CreateOrderRequest) -> models.CreateOrderResponse:
    business = Business(engine=request.app.state.engine)
    order_items = [business_models.RequestOrderItem(
        product_id=item.product_id,
        count=item.quantity) for item in body.items
        ]
    order_id = business.create_order(order_items)
    return models.CreateOrderResponse(order_id=order_id)


@router.get("/orders")
def list_orders(request:Request) -> models.ListOrdersResponse:
    business = Business(engine=request.app.state.engine)
    orders = business.list_orders()
    return models.ListOrdersResponse(
        metadata={"order_count": len(orders)},
        orders=[
            {
                "order_id": order.order_id,
                "total": sum([product.count * product.price for product in order.products]),
                "ordered_date": order.ordered_date,
                "status": order.status
            } for order in orders
        ]
    )
import uuid

from django.db import models
from rest_framework.exceptions import ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import exception_handler as drf_exception_handler


class Entity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Pagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def exception_handler(exc, context):
    from django.core.exceptions import RequestDataTooBig, ValidationError as DjangoValidationError
    from nocta.parsers import RequestBodyTooLarge
    from rest_framework.exceptions import ValidationError

    if isinstance(exc, RequestDataTooBig):
        exc = RequestBodyTooLarge()
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(getattr(exc, "message_dict", None) or exc.messages)
    response = drf_exception_handler(exc, context)
    if response is not None:
        response.data = {
            "error": {
                "code": getattr(exc, "default_code", "error"),
                "message": str(getattr(exc, "detail", "Request failed"))
                if not isinstance(response.data, dict)
                else "Request failed",
                "details": response.data,
            }
        }
    return response


class BoundedSearchFilter(SearchFilter):
    def get_search_terms(self, request):
        if len(request.query_params.get("search", "")) > 200:
            raise ValidationError({"search": "Search is limited to 200 characters"})
        return super().get_search_terms(request)

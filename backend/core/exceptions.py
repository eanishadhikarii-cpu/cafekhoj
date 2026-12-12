import logging
from django.db import DatabaseError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def cafekhoj_exception_handler(exc, context):
    """
    Custom DRF exception handler that converts unhandled database connectivity
    errors into structured JSON 503 responses instead of HTML 500 pages.
    """
    response = exception_handler(exc, context)
    if response is not None:
        return response

    if isinstance(exc, DatabaseError):
        logger.exception('Database error while handling API request')
        return Response(
            {'error': 'The CafeKhoj server is temporarily unavailable. Please try again shortly.'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return None

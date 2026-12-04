import re
import time
import traceback
import uuid

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars


_REQUEST_ID_PATTERN = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
logger = structlog.get_logger('netpulse.request')


class RequestTracingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        clear_contextvars()
        supplied_request_id = request.headers.get('X-Request-ID', '')
        request_id = (
            supplied_request_id
            if _REQUEST_ID_PATTERN.fullmatch(supplied_request_id)
            else uuid.uuid4().hex
        )
        bind_contextvars(request_id=request_id)
        started_at = time.perf_counter()
        response = None

        try:
            response = self.get_response(request)
            response['X-Request-ID'] = request_id
            return response
        except Exception as error:
            logger.error(
                'request_unhandled_exception',
                error_type=type(error).__name__,
                stack_trace=[
                    {
                        'file': frame.filename.rsplit('/', 1)[-1],
                        'line': frame.lineno,
                        'function': frame.name,
                    }
                    for frame in traceback.extract_tb(error.__traceback__)
                ],
            )
            raise
        finally:
            if response is not None:
                resolver_match = getattr(request, 'resolver_match', None)
                path = resolver_match.route if resolver_match else request.path
                logger.info(
                    'request_completed',
                    method=request.method,
                    path=path,
                    status_code=response.status_code,
                    duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
                )
            clear_contextvars()

    def process_exception(self, request, exception):
        resolver_match = getattr(request, 'resolver_match', None)
        logger.error(
            'request_unhandled_exception',
            error_type=type(exception).__name__,
            path=resolver_match.route if resolver_match else request.path,
            stack_trace=[
                {
                    'file': frame.filename.rsplit('/', 1)[-1],
                    'line': frame.lineno,
                    'function': frame.name,
                }
                for frame in traceback.extract_tb(exception.__traceback__)
            ],
        )
        return None

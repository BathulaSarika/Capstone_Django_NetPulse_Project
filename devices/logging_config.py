import logging
import re
import sys

import structlog
from structlog.contextvars import merge_contextvars


_DEVICE_ID_PATTERN = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
_SENSITIVE_FIELDS = {'password', 'token', 'api_key', 'authorization', 'secret'}
_configured = False


def safe_device_id(value):
    if isinstance(value, str) and _DEVICE_ID_PATTERN.fullmatch(value):
        return value
    return None


def redact_sensitive_fields(_logger, _method_name, event_dict):
    def redact(value):
        if isinstance(value, dict):
            return {
                key: '***' if str(key).lower() in _SENSITIVE_FIELDS else redact(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [redact(item) for item in value]
        if isinstance(value, tuple):
            return tuple(redact(item) for item in value)
        return value

    return redact(event_dict)


def log_in_context(context, logger, event, fields):
    context.run(_emit_log_event, logger, event, fields)


def _emit_log_event(logger, event, fields):
    logger.info(event, **fields)


def configure_logging():
    global _configured
    if _configured:
        return

    shared_processors = [
        merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt='iso', key='timestamp', utc=True),
        redact_sensitive_fields,
    ]
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(formatter)

    logger = logging.getLogger('netpulse')
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    _configured = True

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator
import json as json_lib

class JSONType(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return json_lib.dumps(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return json_lib.loads(value)
        return value
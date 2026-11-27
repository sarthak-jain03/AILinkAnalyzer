from __future__ import annotations


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class InvalidURLError(AppError):
    def __init__(self, message: str):
        super().__init__(422, "INVALID_URL", message)


class URLNotAllowedError(AppError):
    def __init__(self, message: str):
        super().__init__(400, "URL_NOT_ALLOWED", message)


class WebsiteFetchError(AppError):
    def __init__(self, message: str, status_code: int = 502, code: str = "WEBSITE_UNREACHABLE"):
        super().__init__(status_code, code, message)


class LLMError(AppError):
    def __init__(self, message: str, code: str = "LLM_ERROR", status_code: int = 503):
        super().__init__(status_code, code, message)

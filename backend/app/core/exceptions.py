from typing import Any, Optional


class DataDoctorError(Exception):
    """Base application exception with HTTP status and structured error payload."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class SessionNotFoundError(DataDoctorError):
    def __init__(self, session_id: str) -> None:
        super().__init__(
            message=f"Dataset session '{session_id}' was not found or has expired.",
            status_code=404,
            error_code="SESSION_NOT_FOUND",
            details={"session_id": session_id},
        )


class UnsupportedFileTypeError(DataDoctorError):
    def __init__(self, filename: str) -> None:
        super().__init__(
            message=f"Unsupported file type for '{filename}'. Only .csv and .xlsx files are allowed.",
            status_code=415,
            error_code="UNSUPPORTED_FILE_TYPE",
            details={"filename": filename},
        )


class FileTooLargeError(DataDoctorError):
    def __init__(self, size_mb: float, max_mb: int) -> None:
        super().__init__(
            message=f"Uploaded file ({size_mb:.2f} MB) exceeds the maximum allowed size of {max_mb} MB.",
            status_code=413,
            error_code="FILE_TOO_LARGE",
            details={"size_mb": round(size_mb, 2), "max_mb": max_mb},
        )


class InvalidDatasetError(DataDoctorError):
    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_DATASET",
            details=details,
        )


class InvalidOperationError(DataDoctorError):
    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_OPERATION",
            details=details,
        )

"""Mapping output writers."""

from src.output.db_writer import DBWriter
from src.output.excel_writer import ExcelWriter
from src.output.s3_uploader import S3Uploader

__all__ = ["ExcelWriter", "S3Uploader", "DBWriter"]

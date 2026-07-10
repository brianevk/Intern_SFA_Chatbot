import 'package:dio/dio.dart';

class ApiException implements Exception {
  final String message;
  final int? statusCode;

  const ApiException({required this.message, this.statusCode});

  factory ApiException.fromDio(DioException e) {
    switch (e.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.receiveTimeout:
        return const ApiException(message: 'Koneksi timeout. Pastikan backend aktif.');
      case DioExceptionType.connectionError:
        return const ApiException(message: 'Tidak dapat terhubung ke server. Periksa koneksi Anda.');
      default:
        final code = e.response?.statusCode;
        final detail = e.response?.data?['detail'] ?? e.message ?? 'Error tidak diketahui';
        return ApiException(message: detail.toString(), statusCode: code);
    }
  }

  @override
  String toString() => 'ApiException: $message';
}

import 'package:dio/dio.dart';
import 'api_endpoints.dart';
import 'api_exception.dart';

class ApiClient {
  static ApiClient? _instance;
  late final Dio _dio;

  ApiClient._internal() {
    _dio = Dio(
      BaseOptions(
        baseUrl: ApiEndpoints.baseUrl,
        connectTimeout: const Duration(seconds: 10),
        receiveTimeout: const Duration(seconds: 120), // LLM can be slow
        headers: {'Content-Type': 'application/json'},
      ),
    );

    _dio.interceptors.add(
      InterceptorsWrapper(
        onError: (DioException e, handler) {
          throw ApiException.fromDio(e);
        },
      ),
    );
  }

  static ApiClient get instance => _instance ??= ApiClient._internal();

  Future<Map<String, dynamic>> post(String path, {required Map<String, dynamic> data}) async {
    try {
      final response = await _dio.post(path, data: data);
      if (response.data is Map<String, dynamic>) {
        return response.data as Map<String, dynamic>;
      }
      throw const ApiException(message: 'Response format tidak valid');
    } on ApiException {
      rethrow;
    } catch (e) {
      throw ApiException(message: 'Gagal terhubung ke server: $e');
    }
  }
}

import '../../../../core/network/api_client.dart';
import '../../../../core/network/api_endpoints.dart';
import '../../../../core/network/api_exception.dart';
import '../models/chat_request_model.dart';
import '../models/ai_response_model.dart';

abstract class ChatRemoteDataSource {
  Future<AiResponseModel> sendMessage(ChatRequestModel request);
  Future<String> generateTitle(String text, {String region = 'Bandung'});
}

class ChatRemoteDataSourceImpl implements ChatRemoteDataSource {
  final ApiClient _apiClient;

  ChatRemoteDataSourceImpl({ApiClient? apiClient})
      : _apiClient = apiClient ?? ApiClient.instance;

  @override
  Future<AiResponseModel> sendMessage(ChatRequestModel request) async {
    try {
      final json = await _apiClient.post(
        ApiEndpoints.chat,
        data: request.toJson(),
      );
      return AiResponseModel.fromJson(json);
    } on ApiException {
      rethrow;
    } catch (e) {
      throw ApiException(message: 'Gagal memproses respons dari server: $e');
    }
  }

  @override
  Future<String> generateTitle(String text, {String region = 'Bandung'}) async {
    try {
      final json = await _apiClient.post(
        ApiEndpoints.generateTitle,
        data: {
          'text': text,
          'region': region,
        },
      );
      return json['title'] as String? ?? 'Percakapan Baru';
    } catch (e) {
      return 'Percakapan Baru';
    }
  }
}

import '../../../../core/network/api_exception.dart';
import '../datasources/chat_remote_datasource.dart';
import '../models/ai_response_model.dart';
import '../models/chat_request_model.dart';

class ChatRepositoryImpl {
  final ChatRemoteDataSource _remoteDataSource;
  String? _sessionId;

  ChatRepositoryImpl({ChatRemoteDataSource? remoteDataSource})
      : _remoteDataSource = remoteDataSource ?? ChatRemoteDataSourceImpl();

  Future<AiResponseModel> sendMessage({
    required String userInput,
    String region = 'Bandung',
  }) async {
    try {
      final request = ChatRequestModel(
        userInput: userInput,
        sessionId: _sessionId,
        region: region,
      );

      final response = await _remoteDataSource.sendMessage(request);

      // Persist session_id for conversation continuity
      if (response.sessionId.isNotEmpty) {
        _sessionId = response.sessionId;
      }

      return response;
    } on ApiException {
      rethrow;
    } catch (e) {
      throw ApiException(message: 'Repository error: $e');
    }
  }

  void resetSession() {
    _sessionId = null;
  }

  Future<String> generateTitle(String text, {String region = 'Bandung'}) {
    return _remoteDataSource.generateTitle(text, region: region);
  }

  Stream<AiResponseModel> sendMessageStream({
    required String userInput,
    String region = 'Bandung',
  }) async* {
    try {
      // Fake initial thinking delay
      await Future.delayed(const Duration(milliseconds: 500));
      yield AiResponseModel(answer: '', sql: '', data: [], columns: [], sessionId: _sessionId ?? '');

      // Call the actual backend which doesn't stream yet
      final response = await sendMessage(userInput: userInput, region: region);

      // Simulate streaming chunks
      final text = response.answer;
      final chunkSize = (text.length / 5).ceil();
      if (chunkSize > 0) {
        String currentText = '';
        for (int i = 0; i < text.length; i += chunkSize) {
          final end = (i + chunkSize < text.length) ? i + chunkSize : text.length;
          currentText += text.substring(i, end);
          yield AiResponseModel(
            answer: currentText, 
            sql: '', 
            data: [], 
            columns: [], 
            sessionId: response.sessionId,
          );
          await Future.delayed(const Duration(milliseconds: 200));
        }
      }

      // Final yield with structured data
      yield response;

    } catch (e) {
      throw ApiException(message: 'Stream error: $e');
    }
  }
}

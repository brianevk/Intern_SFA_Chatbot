// Request model matching the backend ChatRequest schema:
// { user_input: str, session_id: str?, region: str }
class ChatRequestModel {
  final String userInput;
  final String? sessionId;
  final String region;

  const ChatRequestModel({
    required this.userInput,
    this.sessionId,
    this.region = 'Bandung',
  });

  Map<String, dynamic> toJson() => {
        'user_input': userInput,
        if (sessionId != null) 'session_id': sessionId,
        'region': region,
      };
}

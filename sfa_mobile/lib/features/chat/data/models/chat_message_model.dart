import 'dart:convert';

enum MessageSender { user, ai }

enum MessageStatus { pending, sending, sent, failed, loading, streaming, error }

class ChatMessageModel {
  final String id;
  final MessageSender sender;
  final DateTime createdAt;
  final MessageStatus status;

  // Plain text content
  final String text;

  // Structured AI data
  final List<String> tableColumns;
  final List<List<dynamic>> tableData;
  
  // Sprint 5 additions
  final bool isPinned;

  const ChatMessageModel({
    required this.id,
    required this.sender,
    required this.createdAt,
    required this.text,
    this.status = MessageStatus.sent,
    this.tableColumns = const [],
    this.tableData = const [],
    this.isPinned = false,
  });

  bool get isUser => sender == MessageSender.user;
  bool get isAi => sender == MessageSender.ai;
  bool get isLoading => status == MessageStatus.loading || status == MessageStatus.sending;
  bool get isStreaming => status == MessageStatus.streaming;
  bool get isPending => status == MessageStatus.pending;
  bool get isError => status == MessageStatus.error || status == MessageStatus.failed;
  bool get hasTableData => tableColumns.isNotEmpty && tableData.isNotEmpty;

  ChatMessageModel copyWith({
    String? text,
    MessageStatus? status,
    bool? isPinned,
    List<String>? tableColumns,
    List<List<dynamic>>? tableData,
  }) {
    return ChatMessageModel(
      id: id,
      sender: sender,
      createdAt: createdAt,
      text: text ?? this.text,
      status: status ?? this.status,
      tableColumns: tableColumns ?? this.tableColumns,
      tableData: tableData ?? this.tableData,
      isPinned: isPinned ?? this.isPinned,
    );
  }

  factory ChatMessageModel.user({required String id, required String text, MessageStatus status = MessageStatus.sending}) {
    return ChatMessageModel(
      id: id,
      sender: MessageSender.user,
      createdAt: DateTime.now(),
      text: text,
      status: status,
    );
  }

  factory ChatMessageModel.loading({required String id}) {
    return ChatMessageModel(
      id: id,
      sender: MessageSender.ai,
      createdAt: DateTime.now(),
      text: '',
      status: MessageStatus.loading,
    );
  }

  factory ChatMessageModel.error({required String id, required String message}) {
    return ChatMessageModel(
      id: id,
      sender: MessageSender.ai,
      createdAt: DateTime.now(),
      text: message,
      status: MessageStatus.error,
    );
  }

  factory ChatMessageModel.fromAiResponse({
    required String id,
    required dynamic response, // AiResponseModel
  }) {
    return ChatMessageModel(
      id: id,
      sender: MessageSender.ai,
      createdAt: DateTime.now(),
      text: response.answer as String,
      tableColumns: List<String>.from(response.columns ?? []),
      tableData: List<List<dynamic>>.from(response.data ?? []),
      status: MessageStatus.sent,
    );
  }

  Map<String, dynamic> toMap() {
    return {
      'id': id,
      'sender': sender.name,
      'createdAt': createdAt.toIso8601String(),
      'status': status.name,
      'text': text,
      'tableColumns': tableColumns,
      'tableData': tableData,
      'isPinned': isPinned,
    };
  }

  factory ChatMessageModel.fromMap(Map<String, dynamic> map) {
    return ChatMessageModel(
      id: map['id'] as String,
      sender: MessageSender.values.firstWhere((e) => e.name == map['sender']),
      createdAt: DateTime.parse(map['createdAt']),
      status: MessageStatus.values.firstWhere((e) => e.name == map['status'], orElse: () => MessageStatus.sent),
      text: map['text'] as String,
      tableColumns: List<String>.from(map['tableColumns'] ?? []),
      tableData: List<List<dynamic>>.from((map['tableData'] ?? []).map((row) => List<dynamic>.from(row))),
      isPinned: map['isPinned'] as bool? ?? false,
    );
  }
  
  String toJson() => json.encode(toMap());
  
  factory ChatMessageModel.fromJson(String source) => ChatMessageModel.fromMap(json.decode(source));
}

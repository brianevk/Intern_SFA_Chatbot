import 'dart:convert';
import 'package:hive_flutter/hive_flutter.dart';
import '../../../../core/services/cache_service.dart';
import '../models/chat_session_model.dart';
import '../models/chat_message_model.dart';

class ChatLocalDataSource {
  final Box<String> _box;
  static const String _sessionsKey = 'all_chat_sessions';
  static const String _activeSessionIdKey = 'active_session_id';
  static const String _lastBriefingKey = 'last_briefing_message';
  static const String _lastStockKey = 'last_stock_message';

  ChatLocalDataSource() : _box = Hive.box<String>(CacheService.chatSessionBoxName);

  Future<void> saveSessions(List<ChatSessionModel> sessions, String activeSessionId) async {
    final List<Map<String, dynamic>> maps = sessions.map((s) => s.toMap()).toList();
    await _box.put(_sessionsKey, json.encode(maps));
    await _box.put(_activeSessionIdKey, activeSessionId);
  }

  List<ChatSessionModel>? loadSessions() {
    final String? data = _box.get(_sessionsKey);
    if (data == null) return null;

    try {
      final List<dynamic> decoded = json.decode(data);
      return decoded.map((e) => ChatSessionModel.fromMap(e as Map<String, dynamic>)).toList();
    } catch (e) {
      return null;
    }
  }
  
  String? loadActiveSessionId() {
    return _box.get(_activeSessionIdKey);
  }

  Future<void> saveLastBriefing(ChatMessageModel message) async {
    await _box.put(_lastBriefingKey, message.toJson());
  }

  ChatMessageModel? loadLastBriefing() {
    final data = _box.get(_lastBriefingKey);
    if (data == null) return null;
    try {
      return ChatMessageModel.fromJson(data);
    } catch (e) {
      return null;
    }
  }

  Future<void> saveLastStockQuery(ChatMessageModel message) async {
    await _box.put(_lastStockKey, message.toJson());
  }

  ChatMessageModel? loadLastStockQuery() {
    final data = _box.get(_lastStockKey);
    if (data == null) return null;
    try {
      return ChatMessageModel.fromJson(data);
    } catch (e) {
      return null;
    }
  }

  Future<void> clearAll() async {
    await _box.delete(_sessionsKey);
    await _box.delete(_activeSessionIdKey);
    await _box.delete(_lastBriefingKey);
    await _box.delete(_lastStockKey);
  }
}

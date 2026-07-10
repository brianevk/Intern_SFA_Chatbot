import 'package:hive_flutter/hive_flutter.dart';

class CacheService {
  static const String chatSessionBoxName = 'chat_session_box';
  
  static Future<void> init() async {
    await Hive.initFlutter();
    await Hive.openBox<String>(chatSessionBoxName);
  }
}

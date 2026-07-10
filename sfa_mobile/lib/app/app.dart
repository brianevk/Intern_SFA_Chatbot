import 'package:flutter/material.dart';
import 'theme/app_theme.dart';
import '../features/chat/presentation/pages/chat_page.dart';

class SfaApp extends StatelessWidget {
  const SfaApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'SFA Sales Co-Pilot',
      theme: AppTheme.lightTheme,
      home: const ChatPage(),
      debugShowCheckedModeBanner: false,
    );
  }
}

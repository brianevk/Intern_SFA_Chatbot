import 'package:flutter/material.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../shared/widgets/app_scaffold.dart';
import '../widgets/chat_header.dart';
import '../widgets/chat_message_list.dart';
import '../widgets/quick_action_section.dart';
import '../widgets/chat_composer_section.dart';


class ChatPage extends StatelessWidget {
  const ChatPage({super.key});

  @override
  Widget build(BuildContext context) {
    return AppScaffold(
      safeArea: false,
      backgroundColor: AppColors.appBackground,
      body: Column(
        children: const [
          ChatHeader(),
          Expanded(child: ChatMessageList()),
          QuickActionSection(),
          ChatComposerSection(),
        ],
      ),
    );
  }
}

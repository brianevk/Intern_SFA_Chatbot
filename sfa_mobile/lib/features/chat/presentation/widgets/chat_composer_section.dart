import 'package:flutter/material.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_elevation.dart';
import 'chat_input_bar.dart';

class ChatComposerSection extends StatelessWidget {
  const ChatComposerSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surfaceBackground,
        boxShadow: AppElevation.floatingInputShadow,
      ),
      child: const SafeArea(
        top: false,
        child: ChatInputBar(),
      ),
    );
  }
}

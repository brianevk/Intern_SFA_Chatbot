import 'package:flutter/material.dart';
import '../../data/models/chat_message_model.dart';
import '../../../../app/theme/app_spacing.dart';
import 'ai_text_bubble.dart';
import 'table_preview_card.dart';
import 'ai_response_actions.dart';
import 'summary_card.dart';

class AiResponseGroup extends StatelessWidget {
  final ChatMessageModel message;

  const AiResponseGroup({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.92),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // 1. Text block
          if (message.text.isNotEmpty)
            AiTextBubble(text: message.text),

          // 2. Mock Summary block if text is very short (just as a placeholder feature)
          if (message.text.length < 50 && !message.isError) ...[
             const SizedBox(height: AppSpacing.sm),
             SummaryCardStub(messageId: message.id),
          ],

          // 3. Table data block
          if (message.hasTableData) ...[
            const SizedBox(height: AppSpacing.sm),
            TablePreviewCard(
              messageId: message.id,
              columns: message.tableColumns,
              rows: message.tableData,
            ),
          ],

          // 4. Response Actions
          if (!message.isError)
            AiResponseActions(message: message),
        ],
      ),
    );
  }
}

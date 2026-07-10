import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../data/models/chat_message_model.dart';
import '../providers/chat_provider.dart';
import '../providers/voice_provider.dart';
import '../utils/ai_response_speech_formatter.dart';

class AiResponseActions extends ConsumerWidget {
  final ChatMessageModel message;

  const AiResponseActions({super.key, required this.message});

  void _copyToClipboard(BuildContext context) {
    String textToCopy = message.text;
    if (message.hasTableData) {
      textToCopy += '\n\n[Data Tabel Tersedia: ${message.tableData.length} baris]';
    }
    Clipboard.setData(ClipboardData(text: textToCopy));
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Respons disalin ke clipboard')),
    );
  }

  void _askFollowUp(WidgetRef ref) {
    String prompt = "Berikan analisa lebih detail terkait data tersebut";
    if (message.hasTableData) {
      prompt = "Urutkan data tersebut berdasarkan nilai tertinggi";
    }
    ref.read(chatProvider.notifier).sendMessage(prompt);
  }

  void _toggleSpeak(WidgetRef ref) {
    final textToSpeak = AiResponseSpeechFormatter.format(message);
    ref.read(ttsProvider.notifier).togglePlayback(message.id, textToSpeak);
  }
  
  void _togglePin(WidgetRef ref, BuildContext context) {
    ref.read(chatProvider.notifier).togglePin(message.id);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message.isPinned ? 'Pesan dihapus dari tersimpan' : 'Pesan disimpan ke markah')),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currentlyPlayingId = ref.watch(ttsProvider);
    final isPlaying = currentlyPlayingId == message.id;

    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.sm, bottom: AppSpacing.md),
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.start,
          children: [
            _ActionButton(
              icon: Icons.copy,
              label: 'Salin',
              onTap: () => _copyToClipboard(context),
            ),
            const SizedBox(width: AppSpacing.md),
            _ActionButton(
              icon: Icons.reply,
              label: 'Tanya Lanjut',
              onTap: () => _askFollowUp(ref),
            ),
            const SizedBox(width: AppSpacing.md),
            _ActionButton(
              icon: isPlaying ? Icons.stop_circle : Icons.volume_up,
              label: isPlaying ? 'Berhenti' : 'Dengarkan',
              onTap: () => _toggleSpeak(ref),
              isActive: isPlaying,
            ),
            const SizedBox(width: AppSpacing.md),
            _ActionButton(
              icon: message.isPinned ? Icons.bookmark : Icons.bookmark_border,
              label: message.isPinned ? 'Tersimpan' : 'Simpan',
              onTap: () => _togglePin(ref, context),
              isActive: message.isPinned,
            ),
          ],
        ),
      ),
    );
  }
}

class _ActionButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool isActive;

  const _ActionButton({
    required this.icon,
    required this.label,
    required this.onTap,
    this.isActive = false,
  });

  @override
  Widget build(BuildContext context) {
    final color = isActive ? AppColors.primaryBlue : AppColors.textSecondary;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        child: Row(
          children: [
            Icon(icon, size: 16, color: color),
            const SizedBox(width: 6),
            Text(label, style: AppTextStyles.caption.copyWith(color: color)),
          ],
        ),
      ),
    );
  }
}

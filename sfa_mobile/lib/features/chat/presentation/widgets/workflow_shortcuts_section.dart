import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../providers/chat_provider.dart';

class WorkflowShortcutsSection extends ConsumerWidget {
  const WorkflowShortcutsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Container(
      height: 48,
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
      child: ListView(
        scrollDirection: Axis.horizontal,
        children: [
          _ShortcutChip(
            icon: Icons.assignment,
            label: 'Briefing',
            onTap: () => ref.read(chatProvider.notifier).sendMessage('Berikan briefing operasional hari ini'),
          ),
          const SizedBox(width: AppSpacing.sm),
          _ShortcutChip(
            icon: Icons.money_off,
            label: 'Cek Piutang',
            onTap: () => ref.read(chatProvider.notifier).sendMessage('Tampilkan toko dengan piutang jatuh tempo hari ini'),
          ),
          const SizedBox(width: AppSpacing.sm),
          _ShortcutChip(
            icon: Icons.inventory,
            label: 'Stok Van',
            onTap: () => ref.read(chatProvider.notifier).sendMessage('Cek stok barang di mobil van saya sekarang'),
          ),
          const SizedBox(width: AppSpacing.sm),
          _ShortcutChip(
            icon: Icons.star,
            label: 'Prioritas',
            onTap: () => ref.read(chatProvider.notifier).sendMessage('Toko mana yang harus dikunjungi pertama kali?'),
          ),
        ],
      ),
    );
  }
}

class _ShortcutChip extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  const _ShortcutChip({
    required this.icon,
    required this.label,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return ActionChip(
      avatar: Icon(icon, size: 16, color: AppColors.primaryBlue),
      label: Text(label, style: AppTextStyles.caption.copyWith(color: AppColors.primaryBlue)),
      backgroundColor: AppColors.primaryBlue.withOpacity(0.1),
      side: const BorderSide(color: Colors.transparent),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      onPressed: onTap,
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../shared/widgets/app_chip.dart';
import '../../../../app/theme/app_spacing.dart';
import '../providers/chat_provider.dart';

class _QuickAction {
  final String label;
  final IconData icon;
  final String prompt;
  const _QuickAction({required this.label, required this.icon, required this.prompt});
}

const _quickActions = [
  _QuickAction(label: 'Briefing Hari Ini', icon: Icons.wb_sunny_outlined, prompt: 'Tampilkan briefing penjualan hari ini'),
  _QuickAction(label: 'Cek Stok Van', icon: Icons.inventory_2_outlined, prompt: 'Tampilkan stok produk pada van di region saya'),
  _QuickAction(label: 'Daftar Piutang', icon: Icons.receipt_long_outlined, prompt: 'Tampilkan daftar transaksi terbaru di region saya'),
  _QuickAction(label: 'Toko Terdekat', icon: Icons.location_on_outlined, prompt: 'Tampilkan daftar toko di region saya'),
  _QuickAction(label: 'Omzet Toko', icon: Icons.bar_chart_outlined, prompt: 'Siapa toko dengan total omzet tertinggi di region saya?'),
];

class QuickActionChips extends ConsumerWidget {
  const QuickActionChips({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isSending = ref.watch(chatIsSendingProvider);

    return SizedBox(
      height: 44,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
        itemCount: _quickActions.length,
        separatorBuilder: (_, __) => const SizedBox(width: AppSpacing.xs),
        itemBuilder: (context, index) {
          final action = _quickActions[index];
          return AppChip(
            label: action.label,
            icon: action.icon,
            onTap: isSending
                ? null
                : () => ref.read(chatProvider.notifier).sendMessage(action.prompt),
          );
        },
      ),
    );
  }
}

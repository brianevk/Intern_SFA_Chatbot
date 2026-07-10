import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../shared/widgets/status_badge.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_colors.dart';
import '../providers/chat_ui_provider.dart';

class AlertCardStub extends ConsumerWidget {
  final String messageId;

  const AlertCardStub({super.key, required this.messageId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final expansionKey = '${messageId}_alert';
    final isExpanded = ref.watch(expandedCardsProvider).contains(expansionKey);

    return Container(
      width: MediaQuery.of(context).size.width * 0.85,
      margin: const EdgeInsets.only(bottom: AppSpacing.xs),
      child: AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            InkWell(
              onTap: () => ref.read(expandedCardsProvider.notifier).toggle(expansionKey),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const StatusBadge(text: 'Peringatan Piutang', status: BadgeStatus.error),
                  Icon(
                    isExpanded ? Icons.expand_less : Icons.expand_more,
                    color: AppColors.textSecondary,
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text('Toko Makmur memiliki piutang jatuh tempo sebesar Rp 2.500.000.', style: AppTextStyles.bodyRegular),
            
            if (isExpanded) ...[
              const SizedBox(height: AppSpacing.xs),
              Text('Detail Faktur: INV-20231015-001', style: AppTextStyles.bodyRegular),
              const SizedBox(height: 2),
              Text('Tanggal Jatuh Tempo: 15 Okt 2023', style: AppTextStyles.bodyRegular),
              const SizedBox(height: AppSpacing.xs),
              Text('Tidak disarankan untuk penambahan barang sebelum pelunasan.', style: AppTextStyles.caption),
            ],
          ],
        ),
      ),
    );
  }
}

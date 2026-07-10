import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../shared/widgets/primary_button.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_colors.dart';
import '../providers/chat_ui_provider.dart';
import 'table_bottom_sheet.dart';

class TablePreviewCard extends ConsumerWidget {
  final String messageId;
  final List<String> columns;
  final List<List<dynamic>> rows;
  final String? title;

  const TablePreviewCard({
    super.key,
    required this.messageId,
    required this.columns,
    required this.rows,
    this.title,
  });

  String _parseColumnLabel(String column) {
    if (column.startsWith('{') && column.endsWith('}')) {
      final match = RegExp(r'label:\s*([^,}]+)').firstMatch(column);
      if (match != null) {
        return match.group(1)?.trim() ?? column;
      }
    }
    return column;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final expansionKey = '${messageId}_table';
    final isExpanded = ref.watch(expandedCardsProvider).contains(expansionKey);

    final displayCount = isExpanded ? 5 : 3;
    final displayRows = rows.take(displayCount).toList();

    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          InkWell(
            onTap: () => ref.read(expandedCardsProvider.notifier).toggle(expansionKey),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    const Icon(Icons.table_chart_outlined, color: AppColors.primaryBlue, size: 18),
                    const SizedBox(width: AppSpacing.xs),
                    Text(
                      title ?? 'Data (${rows.length} baris)',
                      style: AppTextStyles.cardTitle,
                    ),
                  ],
                ),
                if (rows.length > 3)
                  Icon(
                    isExpanded ? Icons.expand_less : Icons.expand_more,
                    color: AppColors.textSecondary,
                  ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          Container(
            decoration: BoxDecoration(
              color: AppColors.appBackground,
              borderRadius: BorderRadius.circular(8),
            ),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (columns.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.all(8),
                      child: Row(
                        children: columns
                            .map((c) => Container(
                                  width: 110,
                                  padding: const EdgeInsets.only(right: 8),
                                  child: Text(
                                    _parseColumnLabel(c),
                                    style: AppTextStyles.smallLabel.copyWith(
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textSecondary,
                                    ),
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ))
                            .toList(),
                      ),
                    ),
                  const Divider(height: 1),
                  ...displayRows.map((row) => Padding(
                        padding: const EdgeInsets.all(8),
                        child: Row(
                          children: row
                              .take(columns.length)
                              .map((cell) => Container(
                                    width: 110,
                                    padding: const EdgeInsets.only(right: 8),
                                    child: Text(
                                      cell?.toString() ?? '-',
                                      style: AppTextStyles.bodyRegular,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ))
                              .toList(),
                        ),
                      )),
                ],
              ),
            ),
          ),
          if (rows.length > displayCount)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                '+ ${rows.length - displayCount} baris lainnya...',
                style: AppTextStyles.caption,
              ),
            ),
          const SizedBox(height: AppSpacing.md),
          PrimaryButton(
            label: 'Lihat Tabel Detail',
            icon: Icons.fullscreen,
            onPressed: () {
              showModalBottomSheet(
                context: context,
                isScrollControlled: true,
                backgroundColor: Colors.transparent,
                builder: (_) => TableBottomSheet(
                  columns: columns,
                  rows: rows,
                  title: title,
                ),
              );
            },
          ),
        ],
      ),
    );
  }
}

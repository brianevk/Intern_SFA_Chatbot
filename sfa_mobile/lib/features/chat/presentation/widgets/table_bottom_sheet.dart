import 'package:flutter/material.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../shared/widgets/app_icon_button.dart';

class TableBottomSheet extends StatelessWidget {
  final List<String> columns;
  final List<List<dynamic>> rows;
  final String? title;

  const TableBottomSheet({
    super.key,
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
  Widget build(BuildContext context) {
    return Container(
      height: MediaQuery.of(context).size.height * 0.75,
      decoration: const BoxDecoration(
        color: AppColors.surfaceBackground,
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      child: Column(
        children: [
          // Handle bar
          Container(
            margin: const EdgeInsets.only(top: AppSpacing.sm),
            width: 40,
            height: 4,
            decoration: BoxDecoration(
              color: AppColors.borderStrong,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(title ?? 'Detail Data (${rows.length} baris)',
                    style: AppTextStyles.sectionTitle),
                AppIconButton(
                  icon: Icons.close,
                  onTap: () => Navigator.pop(context),
                ),
              ],
            ),
          ),
          const Divider(height: 1),
          Expanded(
            child: SingleChildScrollView(
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  headingRowColor: WidgetStateProperty.all(AppColors.appBackground),
                  headingTextStyle: AppTextStyles.smallLabel.copyWith(
                    fontWeight: FontWeight.w700,
                    color: AppColors.textSecondary,
                  ),
                  dataTextStyle: AppTextStyles.bodyRegular,
                  columns: columns
                      .map((c) => DataColumn(label: Text(_parseColumnLabel(c))))
                      .toList(),
                  rows: rows
                      .map((row) => DataRow(
                            cells: row
                                .take(columns.length)
                                .map((cell) => DataCell(Text(cell?.toString() ?? '-')))
                                .toList(),
                          ))
                      .toList(),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// Keep stub name for backward compat
class TableBottomSheetStub extends StatelessWidget {
  const TableBottomSheetStub({super.key});
  @override
  Widget build(BuildContext context) {
    return const TableBottomSheet(columns: ['Kolom'], rows: []);
  }
}

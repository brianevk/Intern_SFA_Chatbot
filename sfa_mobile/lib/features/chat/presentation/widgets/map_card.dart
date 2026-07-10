import 'package:flutter/material.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../app/theme/app_text_styles.dart';

class MapCardStub extends StatelessWidget {
  const MapCardStub({super.key});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      child: Text('Map View Placeholder', style: AppTextStyles.cardTitle),
    );
  }
}

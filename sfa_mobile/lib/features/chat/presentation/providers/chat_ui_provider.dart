import 'package:flutter_riverpod/flutter_riverpod.dart';

// Keeps track of which AI cards are currently expanded.
// We use a Set of strings (e.g., messageId + blockType) for lightweight tracking.
class ExpandedCardsNotifier extends StateNotifier<Set<String>> {
  ExpandedCardsNotifier() : super({});

  void toggle(String key) {
    if (state.contains(key)) {
      state = {...state}..remove(key);
    } else {
      state = {...state}..add(key);
    }
  }

  bool isExpanded(String key) => state.contains(key);
}

final expandedCardsProvider = StateNotifierProvider<ExpandedCardsNotifier, Set<String>>((ref) {
  return ExpandedCardsNotifier();
});

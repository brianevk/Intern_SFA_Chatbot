import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../../core/services/connectivity_service.dart';

final connectivityServiceProvider = Provider((ref) => ConnectivityService());

final connectivityStatusProvider = StreamProvider<AppConnectivityStatus>((ref) {
  final service = ref.watch(connectivityServiceProvider);
  return service.connectivityStream;
});

final currentConnectivityProvider = FutureProvider<AppConnectivityStatus>((ref) async {
  final service = ref.watch(connectivityServiceProvider);
  return service.checkCurrentStatus();
});

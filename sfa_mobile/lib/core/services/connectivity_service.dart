import 'package:connectivity_plus/connectivity_plus.dart';

enum AppConnectivityStatus { online, offline }

class ConnectivityService {
  final Connectivity _connectivity = Connectivity();

  Stream<AppConnectivityStatus> get connectivityStream {
    return _connectivity.onConnectivityChanged.map((results) {
      // In connectivity_plus > 5.0, results is List<ConnectivityResult>
      // We check if any of the results indicate an active connection
      final hasConnection = results.any((result) => 
          result == ConnectivityResult.mobile || 
          result == ConnectivityResult.wifi ||
          result == ConnectivityResult.ethernet);
      
      return hasConnection ? AppConnectivityStatus.online : AppConnectivityStatus.offline;
    });
  }

  Future<AppConnectivityStatus> checkCurrentStatus() async {
    final results = await _connectivity.checkConnectivity();
    final hasConnection = results.any((result) => 
        result == ConnectivityResult.mobile || 
        result == ConnectivityResult.wifi ||
        result == ConnectivityResult.ethernet);
    return hasConnection ? AppConnectivityStatus.online : AppConnectivityStatus.offline;
  }
}

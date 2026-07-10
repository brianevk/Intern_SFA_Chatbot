import 'package:flutter_tts/flutter_tts.dart';

class TtsService {
  final FlutterTts _flutterTts = FlutterTts();
  bool _isInitialized = false;

  Future<void> _initIfNeeded() async {
    if (_isInitialized) return;
    
    // Always attempt to set language first as fallback
    await _flutterTts.setLanguage("id-ID");
    
    try {
      final List<dynamic>? voices = await _flutterTts.getVoices;
      if (voices != null) {
        Map<String, String>? indonesianVoice;
        
        // Convert to a strongly typed map list and find id-ID
        for (var voice in voices) {
          if (voice is Map) {
            final locale = voice["locale"]?.toString().toLowerCase() ?? "";
            final name = voice["name"]?.toString() ?? "";
            
            if (locale.startsWith("id-id") || locale == "id") {
              indonesianVoice = {"name": name, "locale": voice["locale"].toString()};
              break;
            }
          }
        }
        
        if (indonesianVoice != null) {
          await _flutterTts.setVoice(indonesianVoice);
        }
      }
    } catch (e) {
      // Fallback gracefully if getting voices fails
      print('Failed to set Indonesian voice: $e');
    }
    
    await _flutterTts.setSpeechRate(0.5);
    await _flutterTts.setVolume(1.0);
    await _flutterTts.setPitch(1.0);
    _isInitialized = true;
  }

  Future<void> speak(String text) async {
    await _initIfNeeded();
    await _flutterTts.speak(text);
  }

  Future<void> stop() async {
    await _flutterTts.stop();
  }

  void setCompletionHandler(void Function() handler) {
    _flutterTts.setCompletionHandler(handler);
  }

  void setCancelHandler(void Function() handler) {
    _flutterTts.setCancelHandler(handler);
  }
}

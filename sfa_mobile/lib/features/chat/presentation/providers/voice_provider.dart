import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../../core/services/tts_service.dart';
import '../../../../../core/services/speech_service.dart';

// --- TTS Provider ---

final ttsServiceProvider = Provider((ref) => TtsService());

class TtsNotifier extends StateNotifier<String?> {
  final TtsService _ttsService;

  TtsNotifier(this._ttsService) : super(null) {
    _ttsService.setCompletionHandler(() {
      state = null; // Clear playing state when done
    });
    _ttsService.setCancelHandler(() {
      state = null;
    });
  }

  Future<void> togglePlayback(String messageId, String textToSpeak) async {
    if (state == messageId) {
      // Currently playing this message, so stop it
      await _ttsService.stop();
      state = null;
    } else {
      // Playing a different message or nothing
      if (state != null) {
        await _ttsService.stop();
      }
      state = messageId;
      await _ttsService.speak(textToSpeak);
    }
  }

  Future<void> stop() async {
    await _ttsService.stop();
    state = null;
  }
}

final ttsProvider = StateNotifierProvider<TtsNotifier, String?>((ref) {
  return TtsNotifier(ref.watch(ttsServiceProvider));
});

// --- STT Provider ---

final speechServiceProvider = Provider((ref) => SpeechService());

class SpeechState {
  final bool isListening;
  final String recognizedText;
  final String? error;

  SpeechState({this.isListening = false, this.recognizedText = '', this.error});

  SpeechState copyWith({bool? isListening, String? recognizedText, String? error}) {
    return SpeechState(
      isListening: isListening ?? this.isListening,
      recognizedText: recognizedText ?? this.recognizedText,
      error: error ?? this.error,
    );
  }
}

class SpeechNotifier extends StateNotifier<SpeechState> {
  final SpeechService _speechService;

  SpeechNotifier(this._speechService) : super(SpeechState()) {
    _speechService.initialize();
  }

  Future<void> toggleListening() async {
    if (state.isListening) {
      await _speechService.stopListening();
      state = state.copyWith(isListening: false);
    } else {
      final canListen = await _speechService.initialize();
      if (!canListen) {
        state = state.copyWith(error: 'Izin mikrofon ditolak atau tidak didukung.');
        return;
      }
      
      state = state.copyWith(isListening: true, recognizedText: '', error: null);
      
      await _speechService.startListening(
        onResult: (text) {
          state = state.copyWith(recognizedText: text);
        },
        onDone: () {
          // Handled internally by speech_to_text plugin when it stops automatically
        },
      );
    }
  }

  void stopListening() {
    if (state.isListening) {
      _speechService.stopListening();
      state = state.copyWith(isListening: false);
    }
  }
  
  void clear() {
    state = SpeechState();
  }
}

final speechProvider = StateNotifierProvider<SpeechNotifier, SpeechState>((ref) {
  return SpeechNotifier(ref.watch(speechServiceProvider));
});

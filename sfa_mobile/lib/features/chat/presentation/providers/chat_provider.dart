import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';
import '../../data/models/chat_message_model.dart';
import '../../data/models/chat_session_model.dart';
import '../../data/models/ai_response_model.dart';
import '../../data/repositories/chat_repository_impl.dart';
import '../../data/datasources/chat_local_datasource.dart';
import '../../../../core/network/api_exception.dart';
import '../../../../core/services/connectivity_service.dart';
import 'connectivity_provider.dart';

const _uuid = Uuid();

class ChatProviderState {
  final String activeSessionId;
  final List<ChatSessionModel> sessions;

  ChatProviderState({required this.activeSessionId, required this.sessions});

  ChatProviderState copyWith({String? activeSessionId, List<ChatSessionModel>? sessions}) {
    return ChatProviderState(
      activeSessionId: activeSessionId ?? this.activeSessionId,
      sessions: sessions ?? this.sessions,
    );
  }
  
  ChatSessionModel get activeSession => sessions.firstWhere((s) => s.id == activeSessionId, orElse: () => sessions.first);
}

class ChatNotifier extends StateNotifier<ChatProviderState> {
  final ChatRepositoryImpl _repository;
  final ChatLocalDataSource _localDataSource;
  final ConnectivityService _connectivityService;

  ChatNotifier(this._repository, this._localDataSource, this._connectivityService) : super(_defaultState()) {
    _loadSession();
    _listenToConnectivity();
  }

  void _listenToConnectivity() {
    _connectivityService.connectivityStream.listen((status) {
      if (status == AppConnectivityStatus.online) {
        _processPendingMessages();
      }
    });
  }

  Future<void> _processPendingMessages() async {
    // Collect all pending messages across all sessions
    for (var session in state.sessions) {
      final pendingMessages = session.messages.where((m) => m.status == MessageStatus.pending).toList();
      for (var pendingMsg in pendingMessages) {
        // Only process if this session is still the active one, or we switch to it?
        // Let's just process if it's the active session for now to keep UI logic simple,
        // or process in background. For safety, let's just process active session pending.
        if (session.id == state.activeSessionId) {
          await retryMessage(pendingMsg.id, isPendingResend: true);
        }
      }
    }
  }

  static ChatProviderState _defaultState() {
    final sessionId = _uuid.v4();
    return ChatProviderState(
      activeSessionId: sessionId,
      sessions: [
        ChatSessionModel(
          id: sessionId,
          title: 'Percakapan Baru',
          createdAt: DateTime.now(),
          updatedAt: DateTime.now(),
          messages: _initialMessages(),
        )
      ],
    );
  }

  static List<ChatMessageModel> _initialMessages() {
    return [
      ChatMessageModel(
        id: _uuid.v4(),
        sender: MessageSender.ai,
        createdAt: DateTime.now(),
        text: 'Halo! Saya SFA Sales Co-Pilot. Saya siap membantu Anda cek stok, pantau piutang, dan prioritas outlet hari ini. Coba tanyakan sesuatu!',
      ),
    ];
  }

  void _loadSession() {
    final savedSessions = _localDataSource.loadSessions();
    final savedActiveId = _localDataSource.loadActiveSessionId();
    
    if (savedSessions != null && savedSessions.isNotEmpty) {
      // Clear out any loading states that might have been saved by mistake
      final cleanedSessions = savedSessions.map((session) {
        return session.copyWith(
          messages: session.messages.where((m) => !m.isLoading).toList(),
        );
      }).toList();
      
      final activeId = (savedActiveId != null && cleanedSessions.any((s) => s.id == savedActiveId)) 
          ? savedActiveId 
          : cleanedSessions.first.id;

      state = ChatProviderState(activeSessionId: activeId, sessions: cleanedSessions);
    } else {
      _saveSession();
    }
  }

  void _saveSession() {
    _localDataSource.saveSessions(state.sessions, state.activeSessionId);
  }

  void createNewSession() {
    final sessionId = _uuid.v4();
    final newSession = ChatSessionModel(
      id: sessionId,
      title: 'Percakapan Baru',
      createdAt: DateTime.now(),
      updatedAt: DateTime.now(),
      messages: _initialMessages(),
    );
    state = state.copyWith(
      activeSessionId: sessionId,
      sessions: [newSession, ...state.sessions],
    );
    _repository.resetSession();
    _saveSession();
  }

  void switchSession(String sessionId) {
    if (state.sessions.any((s) => s.id == sessionId)) {
      state = state.copyWith(activeSessionId: sessionId);
      _repository.resetSession(); // Reset backend context when switching
      _saveSession();
    }
  }

  Future<void> _updateActiveSession(List<ChatMessageModel> messages) async {
    final activeSession = state.activeSession;
    
    // Auto-generate title if this is the first user message
    String title = activeSession.title;
    if (title == 'Percakapan Baru') {
      final firstUserMsg = messages.where((m) => m.isUser).firstOrNull;
      if (firstUserMsg != null) {
        // Optimistically set to substring first
        final text = firstUserMsg.text;
        title = text.length > 25 ? '${text.substring(0, 25)}...' : text;
        
        // Fetch real title in background
        _repository.generateTitle(text).then((generatedTitle) {
          if (generatedTitle.isNotEmpty && generatedTitle != 'Percakapan Baru') {
            final currentStateSession = state.activeSession;
            if (currentStateSession.id == activeSession.id) {
              final updatedWithAiTitle = currentStateSession.copyWith(title: generatedTitle);
              final newSessions = state.sessions.map((s) => s.id == activeSession.id ? updatedWithAiTitle : s).toList();
              state = state.copyWith(sessions: newSessions);
              _saveSession();
            }
          }
        });
      }
    }

    final updatedSession = activeSession.copyWith(
      messages: messages,
      updatedAt: DateTime.now(),
      title: title,
    );

    final newSessions = state.sessions.map((s) => s.id == activeSession.id ? updatedSession : s).toList();
    state = state.copyWith(sessions: newSessions);
    _saveSession();
  }

  bool get isSending => state.activeSession.messages.any((m) => m.isLoading || m.isStreaming);

  Future<void> sendMessage(String userInput) async {
    final trimmed = userInput.trim();
    if (trimmed.isEmpty || isSending) return;

    final currentMessages = List<ChatMessageModel>.from(state.activeSession.messages);
    final userMsgId = _uuid.v4();
    
    final status = await _connectivityService.checkCurrentStatus();
    if (status == AppConnectivityStatus.offline) {
      final userMsg = ChatMessageModel.user(id: userMsgId, text: trimmed, status: MessageStatus.pending);
      _updateActiveSession([...currentMessages, userMsg]);
      // Optional: add a lightweight system message or we just rely on the pending status bubble UI
      return;
    }

    final userMsg = ChatMessageModel.user(id: userMsgId, text: trimmed, status: MessageStatus.sending);
    final loadingId = _uuid.v4();
    final loadingMsg = ChatMessageModel.loading(id: loadingId);
    
    _updateActiveSession([...currentMessages, userMsg, loadingMsg]);
    
    await _processMessage(userMsgId, trimmed, loadingId, state.activeSessionId);
  }

  Future<void> retryMessage(String messageId, {bool isPendingResend = false}) async {
    if (isSending && !isPendingResend) return;
    
    final currentMessages = List<ChatMessageModel>.from(state.activeSession.messages);
    final msgIndex = currentMessages.indexWhere((m) => m.id == messageId);
    if (msgIndex == -1) return;
    
    final msg = currentMessages[msgIndex];
    if (msg.status != MessageStatus.failed && msg.status != MessageStatus.pending) return;

    final status = await _connectivityService.checkCurrentStatus();
    if (status == AppConnectivityStatus.offline) return; // Still offline

    final updatedMsg = msg.copyWith(status: MessageStatus.sending);
    currentMessages[msgIndex] = updatedMsg;
    
    // Remove any previous error message bubbles to clean up the UI
    if (msgIndex + 1 < currentMessages.length && currentMessages[msgIndex + 1].status == MessageStatus.error) {
      currentMessages.removeAt(msgIndex + 1);
    } else {
      currentMessages.removeWhere((m) => m.status == MessageStatus.error);
    }
    
    final loadingId = _uuid.v4();
    final loadingMsg = ChatMessageModel.loading(id: loadingId);
    currentMessages.add(loadingMsg);
    
    _updateActiveSession(currentMessages);

    await _processMessage(messageId, msg.text, loadingId, state.activeSessionId);
  }

  Future<void> _processMessage(String userMsgId, String text, String loadingId, String sessionId) async {
    try {
      final stream = _repository.sendMessageStream(userInput: text);
      AiResponseModel? lastResponse;

      await for (final chunk in stream) {
        if (state.activeSessionId != sessionId) return;
        lastResponse = chunk;

        final currentMessages = List<ChatMessageModel>.from(state.activeSession.messages);
        final loadingIndex = currentMessages.indexWhere((m) => m.id == loadingId);
        
        if (loadingIndex != -1) {
          // Update the streaming message
          currentMessages[loadingIndex] = currentMessages[loadingIndex].copyWith(
            text: chunk.answer,
            status: MessageStatus.streaming,
          );
          _updateActiveSession(currentMessages);
        }
      }

      // Finalize when stream completes
      if (state.activeSessionId != sessionId || lastResponse == null) return;
      
      final currentMessages = List<ChatMessageModel>.from(state.activeSession.messages);
      currentMessages.removeWhere((m) => m.id == loadingId);
      
      final userMsgIndex = currentMessages.indexWhere((m) => m.id == userMsgId);
      if (userMsgIndex != -1) {
        currentMessages[userMsgIndex] = currentMessages[userMsgIndex].copyWith(status: MessageStatus.sent);
      }
      
      final aiMsg = ChatMessageModel.fromAiResponse(id: _uuid.v4(), response: lastResponse);
      currentMessages.add(aiMsg);
      _updateActiveSession(currentMessages);
      
      // Sprint 8 - Save to operational cache if relevant
      final lowerText = text.toLowerCase();
      if (lowerText.contains('briefing') || lowerText.contains('kunjungan') || lowerText.contains('target')) {
        _localDataSource.saveLastBriefing(aiMsg);
      } else if (lowerText.contains('stok') || lowerText.contains('stock') || lowerText.contains('sisa')) {
        _localDataSource.saveLastStockQuery(aiMsg);
      }
      
    } catch (e) {
      if (state.activeSessionId != sessionId) return;
      
      final currentMessages = List<ChatMessageModel>.from(state.activeSession.messages);
      currentMessages.removeWhere((m) => m.id == loadingId);
      
      final userMsgIndex = currentMessages.indexWhere((m) => m.id == userMsgId);
      if (userMsgIndex != -1) {
        currentMessages[userMsgIndex] = currentMessages[userMsgIndex].copyWith(status: MessageStatus.failed);
      }
      
      final errorMessage = e is ApiException ? 'Gagal menghubungi server: ${e.message}' : 'Terjadi kesalahan. Silakan coba lagi.';
      currentMessages.add(ChatMessageModel.error(id: _uuid.v4(), message: errorMessage));
      
      _updateActiveSession(currentMessages);
    }
  }

  void togglePin(String messageId) {
    // Find message in all sessions and toggle it
    final newSessions = state.sessions.map((session) {
      final newMessages = session.messages.map((m) {
        if (m.id == messageId) {
          return m.copyWith(isPinned: !m.isPinned);
        }
        return m;
      }).toList();
      return session.copyWith(messages: newMessages);
    }).toList();
    
    state = state.copyWith(sessions: newSessions);
    _saveSession();
  }

  void resetConversation() {
    createNewSession();
  }

  void deleteSession(String sessionId) {
    // 1. Remove from session list
    final newSessions = state.sessions.where((s) => s.id != sessionId).toList();
    
    // 2. Handle active session fallback
    String newActiveId = state.activeSessionId;
    if (state.activeSessionId == sessionId) {
      if (newSessions.isNotEmpty) {
        // Switch to most recent remaining session
        final sortedSessions = List<ChatSessionModel>.from(newSessions)
          ..sort((a, b) => b.updatedAt.compareTo(a.updatedAt));
        newActiveId = sortedSessions.first.id;
        _repository.resetSession();
      } else {
        // Create new empty session
        final newSessionId = _uuid.v4();
        newActiveId = newSessionId;
        newSessions.add(
          ChatSessionModel(
            id: newSessionId,
            title: 'Percakapan Baru',
            createdAt: DateTime.now(),
            updatedAt: DateTime.now(),
            messages: _initialMessages(),
          )
        );
        _repository.resetSession();
      }
    }
    
    state = state.copyWith(activeSessionId: newActiveId, sessions: newSessions);
    
    // 3. Persist deletion (this overwrites the storage with the remaining sessions)
    _saveSession();
  }
}

// Providers
final chatLocalDataSourceProvider = Provider((ref) => ChatLocalDataSource());
final chatRepositoryProvider = Provider((ref) => ChatRepositoryImpl());

final chatProvider = StateNotifierProvider<ChatNotifier, ChatProviderState>((ref) {
  final repo = ref.watch(chatRepositoryProvider);
  final localDs = ref.watch(chatLocalDataSourceProvider);
  final connectivityService = ref.watch(connectivityServiceProvider);
  return ChatNotifier(repo, localDs, connectivityService);
});

final chatMessagesProvider = Provider<List<ChatMessageModel>>((ref) {
  final chatState = ref.watch(chatProvider);
  return chatState.activeSession.messages;
});

final chatIsSendingProvider = Provider<bool>((ref) {
  final messages = ref.watch(chatMessagesProvider);
  return messages.any((m) => m.isLoading || m.isStreaming);
});

final pinnedMessagesProvider = Provider<List<ChatMessageModel>>((ref) {
  final chatState = ref.watch(chatProvider);
  List<ChatMessageModel> pinned = [];
  for (var session in chatState.sessions) {
    pinned.addAll(session.messages.where((m) => m.isPinned));
  }
  return pinned;
});

final chatSessionsProvider = Provider<List<ChatSessionModel>>((ref) {
  return ref.watch(chatProvider).sessions;
});

final activeSessionIdProvider = Provider<String>((ref) {
  return ref.watch(chatProvider).activeSessionId;
});

import '../../data/models/chat_message_model.dart';

class AiResponseSpeechFormatter {
  static String format(ChatMessageModel message) {
    if (message.isError) return message.text;

    final buffer = StringBuffer();
    
    if (message.text.isNotEmpty) {
      buffer.writeln(message.text);
    }

    if (message.hasTableData) {
      buffer.writeln("Berikut adalah rincian data tabel dengan ${message.tableData.length} baris.");
      // Just read the first 2 rows for brevity
      int rowsToRead = message.tableData.length > 2 ? 2 : message.tableData.length;
      for (int i = 0; i < rowsToRead; i++) {
        final row = message.tableData[i];
        buffer.writeln("Baris ${i + 1}: ${row.join(', ')}.");
      }
      if (message.tableData.length > 2) {
        buffer.writeln("Dan ${message.tableData.length - 2} data lainnya yang bisa Anda lihat di tabel.");
      }
    }

    return _stripMarkdown(buffer.toString());
  }

  static String _stripMarkdown(String text) {
    var clean = text.replaceAll(RegExp(r'\*\*|\_\_'), '');
    clean = clean.replaceAll(RegExp(r'#+\s'), '');
    clean = clean.replaceAll(RegExp(r'\[([^\]]+)\]\([^\)]+\)'), r'$1');
    return clean.trim();
  }
}

// Maps the backend ChatResponse:
// { answer: str, sql: str, data: list, columns: list, session_id: str }
class AiResponseModel {
  final String answer;
  final String sql;
  final List<List<dynamic>> data;
  final List<String> columns;
  final String sessionId;

  const AiResponseModel({
    required this.answer,
    required this.sql,
    required this.data,
    required this.columns,
    required this.sessionId,
  });

  factory AiResponseModel.fromJson(Map<String, dynamic> json) {
    // Safely parse data: list of rows (each row can be list or map)
    List<List<dynamic>> parsedData = [];
    if (json['data'] is List) {
      for (final row in (json['data'] as List)) {
        if (row is List) {
          parsedData.add(row);
        } else if (row is Map) {
          parsedData.add(row.values.toList());
        }
      }
    }

    // Safely parse columns
    List<String> parsedColumns = [];
    if (json['columns'] is List) {
      parsedColumns = (json['columns'] as List).map((c) => c?.toString() ?? '').toList();
    }

    return AiResponseModel(
      answer: json['answer']?.toString() ?? '',
      sql: json['sql']?.toString() ?? '',
      data: parsedData,
      columns: parsedColumns,
      sessionId: json['session_id']?.toString() ?? '',
    );
  }

  // Whether this response contains tabular data worth showing
  bool get hasTableData => columns.isNotEmpty && data.isNotEmpty;

  // Number of rows in tabular data
  int get rowCount => data.length;
}

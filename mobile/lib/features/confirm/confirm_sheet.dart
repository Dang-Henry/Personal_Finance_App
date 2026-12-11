import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import '../../core/money.dart';
import '../../data/finance_api.dart';

/// Bottom sheet xác nhận 1 chạm: mỗi giao dịch đề xuất là một thẻ, sửa nhanh số tiền và danh
/// mục, rồi bấm Lưu để gọi /transactions/confirm. Đóng với `true` khi đã lưu.
Future<bool> showConfirmSheet(
  BuildContext context, {
  required FinanceApi api,
  required String rawInput,
  required String inputMethod,
  required ParseResult result,
  required List<Category> categories,
}) async {
  final saved = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => ConfirmSheet(
      api: api,
      rawInput: rawInput,
      inputMethod: inputMethod,
      result: result,
      categories: categories,
    ),
  );
  return saved ?? false;
}

/// Giới hạn của backend (ConfirmRequest.transactions max_length=20).
const maxTransactionsPerSave = 20;

/// Giới hạn của backend (ConfirmItemIn.note max_length=500).
const maxNoteLength = 500;

class _Draft {
  _Draft(this.source, Set<int> knownCategoryIds)
    : amount = TextEditingController(
        text: source.amount == null ? '' : groupDigits(source.amount!),
      ),
      note = TextEditingController(text: source.note),
      // Danh mục đề xuất không có trong danh sách thì để trống, buộc người dùng chọn.
      categoryId = knownCategoryIds.contains(source.categoryId)
          ? source.categoryId
          : null;

  /// UUID cố định cho thẻ này: bấm Lưu lại sau lỗi mạng vẫn gửi cùng id, backend không
  /// lưu trùng.
  final String id = const Uuid().v4();
  final ProposedTransaction source;
  final TextEditingController amount;
  final TextEditingController note;
  int? categoryId;

  void dispose() {
    amount.dispose();
    note.dispose();
  }

  bool get isValid =>
      parseAmountInput(amount.text) != null && categoryId != null;
}

class ConfirmSheet extends StatefulWidget {
  const ConfirmSheet({
    super.key,
    required this.api,
    required this.rawInput,
    required this.inputMethod,
    required this.result,
    required this.categories,
  });

  final FinanceApi api;
  final String rawInput;
  final String inputMethod;
  final ParseResult result;
  final List<Category> categories;

  @override
  State<ConfirmSheet> createState() => _ConfirmSheetState();
}

class _ConfirmSheetState extends State<ConfirmSheet> {
  late final List<_Draft> _drafts = [
    for (final t in widget.result.transactions)
      _Draft(t, {for (final c in widget.categories) c.id}),
  ];

  /// Thẻ đã bỏ: giữ controller tới khi sheet đóng mới dispose, vì ô nhập của thẻ còn
  /// trên cây widget trong khung hình đang dựng lại.
  final List<_Draft> _removed = [];
  bool _saving = false;
  String? _error;

  bool get _tooMany => _drafts.length > maxTransactionsPerSave;

  bool get _canSave =>
      !_saving &&
      _drafts.isNotEmpty &&
      !_tooMany &&
      _drafts.every((d) => d.isValid);

  @override
  void dispose() {
    for (final d in [..._drafts, ..._removed]) {
      d.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    final drafts = [
      for (final d in _drafts)
        ConfirmDraft(
          id: d.id,
          amount: parseAmountInput(d.amount.text)!,
          categoryId: d.categoryId!,
          note: d.note.text.trim(),
          transactionDate: d.source.transactionDate,
          parsedBy: d.source.parsedBy,
          confidenceScore: d.source.confidenceScore,
        ),
    ];
    try {
      await widget.api.confirm(widget.rawInput, widget.inputMethod, drafts);
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = describeError(e);
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final needsReview = widget.result.route != 'ok';
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SafeArea(
        child: ConstrainedBox(
          constraints: BoxConstraints(
            maxHeight: MediaQuery.sizeOf(context).height * 0.85,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 0, 20, 8),
                child: Text(
                  'Xác nhận ${_drafts.length} giao dịch',
                  style: theme.textTheme.titleLarge,
                ),
              ),
              if (widget.result.aiError != null || needsReview)
                _Notice(
                  text:
                      widget.result.aiError ??
                      'Hãy kiểm tra lại số tiền trước khi lưu.',
                ),
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  itemCount: _drafts.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (_, i) => _DraftCard(
                    key: ValueKey('confirm-card-${_drafts[i].id}'),
                    index: i,
                    draft: _drafts[i],
                    categories: widget.categories,
                    onChanged: () => setState(() {}),
                    onRemove: () =>
                        setState(() => _removed.add(_drafts.removeAt(i))),
                  ),
                ),
              ),
              if (_tooMany)
                _Notice(
                  text:
                      'Mỗi lần lưu tối đa $maxTransactionsPerSave giao dịch. '
                      'Hãy bỏ bớt ${_drafts.length - maxTransactionsPerSave} thẻ.',
                ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 10, 20, 0),
                  child: Text(
                    _error!,
                    style: TextStyle(color: theme.colorScheme.error),
                  ),
                ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
                child: FilledButton(
                  key: const Key('confirm-save'),
                  onPressed: _canSave ? _save : null,
                  child: Text(_saving ? 'Đang lưu…' : 'Lưu'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.tertiaryContainer,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Text(text, style: TextStyle(color: scheme.onTertiaryContainer)),
    );
  }
}

class _DraftCard extends StatelessWidget {
  const _DraftCard({
    super.key,
    required this.index,
    required this.draft,
    required this.categories,
    required this.onChanged,
    required this.onRemove,
  });

  final int index;
  final _Draft draft;
  final List<Category> categories;
  final VoidCallback onChanged;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final known = categories.any((c) => c.id == draft.categoryId);
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 8, 6, 14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Giao dịch ${index + 1} · ngày '
                    '${_shortDate(draft.source.transactionDate)}',
                    style: theme.textTheme.titleMedium,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                if (draft.source.parsedBy == 'ai_fallback')
                  Padding(
                    padding: const EdgeInsets.only(right: 4),
                    child: Text('AI', style: theme.textTheme.labelSmall),
                  ),
                IconButton(
                  key: ValueKey('confirm-remove-${draft.id}'),
                  tooltip: 'Bỏ giao dịch này',
                  icon: const Icon(Icons.close),
                  onPressed: onRemove,
                ),
              ],
            ),
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    flex: 2,
                    child: TextFormField(
                      key: ValueKey('confirm-amount-${draft.id}'),
                      controller: draft.amount,
                      keyboardType: TextInputType.number,
                      inputFormatters: [
                        FilteringTextInputFormatter.allow(RegExp(r'[0-9.]')),
                      ],
                      decoration: InputDecoration(
                        labelText: 'Số tiền',
                        suffixText: 'đ',
                        errorText: parseAmountInput(draft.amount.text) == null
                            ? 'Nhập số tiền'
                            : null,
                      ),
                      onChanged: (_) => onChanged(),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    flex: 3,
                    child: DropdownButtonFormField<int>(
                      key: ValueKey('confirm-category-${draft.id}'),
                      initialValue: known ? draft.categoryId : null,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Danh mục'),
                      items: [
                        for (final c in categories)
                          DropdownMenuItem(
                            value: c.id,
                            child: Text(
                              c.name,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                      ],
                      onChanged: (id) {
                        draft.categoryId = id;
                        onChanged();
                      },
                    ),
                  ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.only(right: 8, top: 4),
              child: TextFormField(
                key: ValueKey('confirm-note-${draft.id}'),
                controller: draft.note,
                maxLength: maxNoteLength,
                decoration: const InputDecoration(
                  labelText: 'Ghi chú',
                  counterText: '',
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

String _shortDate(String isoDate) {
  final d = DateTime.parse(isoDate);
  return '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}';
}

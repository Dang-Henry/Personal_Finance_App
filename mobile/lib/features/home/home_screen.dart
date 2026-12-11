import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/finance_api.dart';
import '../confirm/confirm_sheet.dart';
import '../settings/settings_dialog.dart';

/// Màn hình chính: số dư Quỹ tiêu không áy náy, giao dịch gần đây, thanh nhập liệu.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.api});

  final FinanceApi api;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _entry = TextEditingController();
  BudgetSummary? _summary;
  UserSettings? _settings;
  List<TransactionRecord> _recent = const [];
  List<Category> _categories = const [];
  String? _loadError;
  String? _refreshWarning;
  bool _parsing = false;
  bool _isOpeningSettings = false;

  /// Tăng mỗi lần _load chạy; kết quả của lần tải cũ (đến muộn) bị bỏ qua.
  int _loadSeq = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _entry.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final seq = ++_loadSeq;
    try {
      final results = await Future.wait([
        widget.api.getSummary(),
        widget.api.listTransactions(),
        widget.api.getCategories(),
        widget.api.getSettings(),
      ]);
      if (!mounted || seq != _loadSeq) return;
      setState(() {
        _summary = results[0] as BudgetSummary;
        _recent = results[1] as List<TransactionRecord>;
        _categories = results[2] as List<Category>;
        _settings = results[3] as UserSettings;
        _loadError = null;
        _refreshWarning = null;
      });
    } catch (e) {
      if (!mounted || seq != _loadSeq) return;
      setState(() {
        // Đã có số liệu thì giữ nguyên card quỹ, chỉ báo nhẹ; chưa có thì hiện thẻ lỗi.
        if (_summary == null) {
          _loadError = describeError(e);
        } else {
          _refreshWarning = 'Chưa làm mới được số liệu. Kéo xuống để thử lại.';
        }
      });
    }
  }

  /// Danh mục cho sheet xác nhận; tải lại nếu lần tải đầu lỗi. Null nếu vẫn không có.
  Future<List<Category>?> _ensureCategories() async {
    if (_categories.isNotEmpty) return _categories;
    try {
      final cats = await widget.api.getCategories();
      if (mounted) setState(() => _categories = cats);
      if (cats.isNotEmpty) return cats;
    } catch (_) {
      // Báo chung bên dưới.
    }
    _toast(
      'Không tải được danh mục nên chưa thể xác nhận. Kiểm tra mạng rồi thử lại.',
    );
    return null;
  }

  Future<void> _submit() async {
    final text = _entry.text.trim();
    if (text.isEmpty || _parsing) return;
    setState(() => _parsing = true);
    final ParseResult result;
    List<Category>? categories;
    try {
      result = await widget.api.parse(text, 'text');
      if (result.transactions.isNotEmpty) {
        categories = await _ensureCategories();
      }
    } catch (e) {
      _toast(describeError(e));
      return;
    } finally {
      // Khoá nút Gửi suốt lúc gọi /parse và tải lại danh mục; mở khoá trước khi hiện sheet.
      if (mounted) setState(() => _parsing = false);
    }
    if (!mounted) return;
    if (result.transactions.isEmpty) {
      _toast(result.aiError ?? 'Không tìm thấy giao dịch nào trong câu này.');
      return;
    }
    if (categories == null) return;
    try {
      final saved = await showConfirmSheet(
        context,
        api: widget.api,
        rawInput: text,
        inputMethod: 'text',
        result: result,
        categories: categories,
      );
      if (saved) {
        // Báo ngay khi lưu xong; số liệu tải lại sau (lỗi tải lại có cảnh báo riêng).
        _entry.clear();
        _toast('Đã lưu giao dịch.');
        await _load();
      }
    } catch (e) {
      _toast(describeError(e));
    }
  }

  Future<void> _openSettings() async {
    // Chặn bấm đúp: showSettingsDialog chờ /users/me trước khi hiện hộp thoại.
    if (_isOpeningSettings) return;
    _isOpeningSettings = true;
    try {
      if (await showSettingsDialog(context, widget.api)) await _load();
    } catch (e) {
      _toast(describeError(e));
    } finally {
      _isOpeningSettings = false;
    }
  }

  /// Hỏi lại rồi gọi DELETE. Trả về true khi đã xoá trên server (Dismissible mới gỡ dòng).
  Future<bool> _confirmDelete(TransactionRecord t) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Xoá giao dịch này?'),
        content: Text(
          '${t.note?.isNotEmpty == true ? t.note! : _categoryName(t.categoryId)} · '
          '${formatVnd(t.amount)}',
        ),
        actions: [
          TextButton(
            key: const Key('delete-cancel'),
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Huỷ'),
          ),
          FilledButton(
            key: const Key('delete-confirm'),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Xoá'),
          ),
        ],
      ),
    );
    if (ok != true) return false;
    try {
      await widget.api.deleteTransaction(t.id);
      return true;
    } catch (e) {
      _toast(describeError(e));
      return false;
    }
  }

  void _toast(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  String _categoryName(int? id) {
    for (final c in _categories) {
      if (c.id == id) return c.name;
    }
    return 'Chưa phân loại';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Chi tiêu có chủ đích'),
        actions: [
          IconButton(
            key: const Key('open-settings'),
            tooltip: 'Kế hoạch tháng',
            icon: const Icon(Icons.tune),
            onPressed: _openSettings,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            if (_refreshWarning != null && _summary != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(
                  _refreshWarning!,
                  key: const Key('refresh-warning'),
                  style: Theme.of(context).textTheme.bodySmall
                      ?.copyWith(color: Theme.of(context).colorScheme.error),
                ),
              ),
            if (_summary == null && _loadError != null)
              _ErrorCard(message: _loadError!, onRetry: _load)
            else if (_summary == null)
              const Padding(
                padding: EdgeInsets.all(32),
                child: Center(child: CircularProgressIndicator()),
              )
            else
              _FundCard(
                summary: _summary!,
                needsSetup: _settings?.monthlyIncome == 0,
                onSetup: _openSettings,
              ),
            const SizedBox(height: 20),
            Text(
              'Giao dịch tháng này',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 4),
            if (_recent.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 16),
                child: Text(
                  'Chưa có giao dịch. Gõ "cà phê 35k" ở ô bên dưới để bắt đầu.',
                ),
              )
            else
              for (final t in _recent.take(30))
                Dismissible(
                  key: ValueKey('tx-${t.id}'),
                  direction: DismissDirection.endToStart,
                  background: const _DeleteBackground(),
                  confirmDismiss: (_) => _confirmDelete(t),
                  onDismissed: (_) {
                    setState(
                      () => _recent = [
                        for (final r in _recent)
                          if (r.id != t.id) r,
                      ],
                    );
                    _load();
                  },
                  child: ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(
                      t.note?.isNotEmpty == true
                          ? t.note!
                          : _categoryName(t.categoryId),
                    ),
                    subtitle: Text(
                      '${_categoryName(t.categoryId)} · ${_ddmm(t.transactionDate)}',
                    ),
                    trailing: Text(
                      formatVnd(t.amount),
                      style: const TextStyle(
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                  ),
                ),
          ],
        ),
      ),
      bottomNavigationBar: _EntryBar(
        controller: _entry,
        busy: _parsing,
        onSubmit: _submit,
      ),
    );
  }
}

String _ddmm(String isoDate) {
  final d = DateTime.parse(isoDate);
  return '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}';
}

class _FundCard extends StatelessWidget {
  const _FundCard({
    required this.summary,
    required this.needsSetup,
    required this.onSetup,
  });

  final BudgetSummary summary;

  /// Chưa nhập thu nhập tháng (không suy ra từ quỹ = 0: kế hoạch cân bằng cũng ra 0).
  final bool needsSetup;
  final VoidCallback onSetup;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final s = summary;
    final week =
        '${_ddmm(s.weekStart.toIso8601String())} – ${_ddmm(s.weekEnd.toIso8601String())}';
    return Card(
      color: scheme.primaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Quỹ tiêu không áy náy · tuần $week',
              style: theme.textTheme.labelLarge?.copyWith(
                color: scheme.onPrimaryContainer,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              formatVnd(s.remaining),
              key: const Key('fund-remaining'),
              style: theme.textTheme.displaySmall?.copyWith(
                color: s.isOverBudget
                    ? scheme.error
                    : scheme.onPrimaryContainer,
                fontWeight: FontWeight.w600,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
            Text(
              'còn lại trong ${formatVnd(s.available)} · đã chi ${formatVnd(s.spent)}',
              style: theme.textTheme.bodyMedium?.copyWith(
                color: scheme.onPrimaryContainer,
              ),
            ),
            if (s.carryOver > 0)
              _Line(
                'Cộng dồn từ các tuần trước: +${formatVnd(s.carryOver)}',
                scheme.onPrimaryContainer,
              ),
            if (s.isOverBudget)
              _Line(
                'Tuần này đã vượt quỹ ${formatVnd(-s.remaining)}. Không sao, chậm lại một chút nhé.',
                scheme.error,
              ),
            if (s.lastWeekOverspent > 0)
              _Line(
                'Tuần trước vượt ${formatVnd(s.lastWeekOverspent)} (không trừ vào tuần này).',
                scheme.onPrimaryContainer,
              ),
            if (s.planExceedsIncome)
              _Line(
                'Chi cố định và tiết kiệm đang vượt thu nhập. Hãy xem lại kế hoạch tháng.',
                scheme.error,
              ),
            if (needsSetup) ...[
              const SizedBox(height: 12),
              FilledButton.tonal(
                onPressed: onSetup,
                child: const Text('Nhập thu nhập tháng để tính quỹ'),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _Line extends StatelessWidget {
  const _Line(this.text, this.color);

  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 6),
    child: Text(
      text,
      style: Theme.of(context).textTheme.bodySmall?.copyWith(color: color),
    ),
  );
}

class _ErrorCard extends StatelessWidget {
  const _ErrorCard({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(message),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: onRetry, child: const Text('Thử lại')),
        ],
      ),
    ),
  );
}

class _EntryBar extends StatelessWidget {
  const _EntryBar({
    required this.controller,
    required this.busy,
    required this.onSubmit,
  });

  final TextEditingController controller;
  final bool busy;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) => SafeArea(
    child: Padding(
      padding: EdgeInsets.fromLTRB(
        12,
        8,
        8,
        8 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              key: const Key('entry-field'),
              controller: controller,
              textInputAction: TextInputAction.send,
              onSubmitted: (_) => onSubmit(),
              decoration: const InputDecoration(
                hintText: 'VD: cà phê 35k, đổ xăng 80k',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
          ),
          const SizedBox(width: 8),
          IconButton.filled(
            key: const Key('entry-send'),
            tooltip: 'Phân tích',
            onPressed: busy ? null : onSubmit,
            icon: busy
                ? const SizedBox.square(
                    dimension: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.send),
          ),
        ],
      ),
    ),
  );
}

class _DeleteBackground extends StatelessWidget {
  const _DeleteBackground();

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      color: scheme.errorContainer,
      alignment: Alignment.centerRight,
      padding: const EdgeInsets.only(right: 16),
      child: Icon(Icons.delete_outline, color: scheme.onErrorContainer),
    );
  }
}

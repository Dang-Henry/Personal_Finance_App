import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/finance_api.dart';

/// Nhập thu nhập tháng, chi cố định, mục tiêu tiết kiệm. Trả về true khi đã lưu.
Future<bool> showSettingsDialog(BuildContext context, FinanceApi api) async {
  final current = await api.getSettings();
  if (!context.mounted) return false;
  final saved = await showDialog<bool>(
    context: context,
    builder: (_) => _SettingsDialog(api: api, current: current),
  );
  return saved ?? false;
}

class _SettingsDialog extends StatefulWidget {
  const _SettingsDialog({required this.api, required this.current});

  final FinanceApi api;
  final UserSettings current;

  @override
  State<_SettingsDialog> createState() => _SettingsDialogState();
}

class _SettingsDialogState extends State<_SettingsDialog> {
  late final _income = TextEditingController(
    text: _initial(widget.current.monthlyIncome),
  );
  late final _fixed = TextEditingController(
    text: _initial(widget.current.fixedExpenses),
  );
  late final _savings = TextEditingController(
    text: _initial(widget.current.savingsGoal),
  );
  bool _saving = false;
  String? _error;

  static String _initial(int v) => v == 0 ? '' : groupDigits(v);

  /// Ô trống = 0. Ô có chữ nhưng đọc không ra số hợp lệ (sai định dạng, vượt 10^12) = null,
  /// để báo lỗi tại ô đó và khoá Lưu thay vì lặng lẽ lưu thành 0.
  static int? _value(TextEditingController c) =>
      c.text.trim().isEmpty ? 0 : parseAmountInput(c.text, allowZero: true);

  bool get _allValid =>
      [_income, _fixed, _savings].every((c) => _value(c) != null);

  /// Thu nhập − chi cố định − tiết kiệm (chưa chia). Âm nghĩa là kế hoạch vượt thu nhập,
  /// giống backend (Python `//` làm tròn xuống nên mọi số âm đều thành tuần âm).
  int get _monthlyLeft =>
      _value(_income)! - _value(_fixed)! - _value(_savings)!;

  @override
  void dispose() {
    _income.dispose();
    _fixed.dispose();
    _savings.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await widget.api.updateSettings(
        UserSettings(
          monthlyIncome: _value(_income)!,
          fixedExpenses: _value(_fixed)!,
          savingsGoal: _value(_savings)!,
        ),
      );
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

  Widget _field(String label, TextEditingController c, String key) => TextField(
    key: Key(key),
    controller: c,
    keyboardType: TextInputType.number,
    inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9.]'))],
    decoration: InputDecoration(
      labelText: label,
      suffixText: 'đ',
      errorText: _value(c) == null ? 'Số tiền không hợp lệ' : null,
    ),
    onChanged: (_) => setState(() {}),
  );

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final left = _allValid ? _monthlyLeft : null;
    return AlertDialog(
      title: const Text('Kế hoạch tháng'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _field('Thu nhập tháng', _income, 'settings-income'),
            _field('Chi cố định (nhà, điện, nước…)', _fixed, 'settings-fixed'),
            _field('Mục tiêu tiết kiệm', _savings, 'settings-savings'),
            const SizedBox(height: 16),
            Text(switch (left) {
              null => 'Sửa ô bị lỗi để xem quỹ tuần.',
              < 0 => 'Chi cố định và tiết kiệm đang vượt thu nhập.',
              _ => 'Quỹ tiêu không áy náy: ${formatVnd(left ~/ 4)}/tuần',
            }, style: theme.textTheme.titleSmall),
            const SizedBox(height: 8),
            Text(
              'Đổi số sẽ đặt lại phần cộng dồn từ các tuần trước.',
              style: theme.textTheme.bodySmall,
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Huỷ'),
        ),
        FilledButton(
          key: const Key('settings-save'),
          onPressed: _saving || !_allValid ? null : _save,
          child: const Text('Lưu'),
        ),
      ],
    );
  }
}

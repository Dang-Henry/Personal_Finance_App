import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:material_ui/material_ui.dart';

import 'core/api_client.dart';
import 'core/config.dart';
import 'core/device_id.dart';
import 'data/finance_api.dart';
import 'features/home/home_screen.dart';

void main() {
  final deviceIds = DeviceIdStore(const FlutterSecureStorage());
  final api = HttpFinanceApi(
    createApiClient(baseUrl: apiBaseUrl, deviceId: deviceIds.get),
  );
  runApp(PersonalFinanceApp(api: api));
}

class PersonalFinanceApp extends StatelessWidget {
  const PersonalFinanceApp({super.key, required this.api});

  final FinanceApi api;

  @override
  Widget build(BuildContext context) {
    const seed = Color(0xFF1F7A5C);
    return MaterialApp(
      title: 'Chi tiêu có chủ đích',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: seed)),
      darkTheme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: seed,
          brightness: Brightness.dark,
        ),
      ),
      home: HomeScreen(api: api),
    );
  }
}

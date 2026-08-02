import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/theme/app_theme.dart';
import 'core/providers/theme_provider.dart';
import 'features/shell/app_shell.dart';
import 'liquid_glass_wrapper.dart'; // Import the new wrapper

void main() {
  runApp(
    const ProviderScope(
      child: TradeBullApp(),
    ),
  );
}

class TradeBullApp extends ConsumerWidget {
  const TradeBullApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeProvider);

    return MaterialApp(
      title: 'TradeBull AI',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      darkTheme: AppTheme.darkTheme,
      themeMode: themeMode,
      // Use the builder to wrap the entire app content with LiquidGlassWrapper
      builder: (context, child) {
        return LiquidGlassWrapper(
          child: child!, // The child here will be the AppShell or current route
        );
      },
      home: const AppShell(), // home is still needed for the initial route
    );
  }
}

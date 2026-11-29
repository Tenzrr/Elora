import 'dart:convert';
import 'dart:io';

import 'package:elora_mobile/core/network/api_client.dart';
import 'package:elora_mobile/core/providers.dart';
import 'package:elora_mobile/core/theme/app_theme.dart';
import 'package:elora_mobile/features/produce_quality/quality_provider.dart';
import 'package:elora_mobile/features/produce_quality/quality_screen.dart';
import 'package:elora_mobile/l10n/generated/app_localizations.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:image_picker/image_picker.dart';

void main() {
  setUpAll(() async {
    final font = FontLoader('Inter')
      ..addFont(rootBundle.load('assets/fonts/Inter-Regular.ttf'));
    await font.load();
    final icons = FontLoader('MaterialIcons')
      ..addFont(rootBundle.load('fonts/MaterialIcons-Regular.otf'));
    await icons.load();
  });

  testWidgets('preview posts citrus quality and shows no percentage', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final bytes = File('test/fixtures/scan-synthetic.png').readAsBytesSync();
    final bodies = <String>[];
    final api = EloraApiClient(
      baseUrl: 'https://example.test',
      token: (_) async => 'fixture-token',
      client: MockClient((request) async {
        expect(request.url.path, '/api/v1/scans/preview/quality');
        bodies.add(latin1.decode(request.bodyBytes));
        return http.Response(
          jsonEncode({
            'label_id': 'fresh',
            'subtype': 'orange',
            'model_id': 'citrus-quality-mobilenetv2',
            'model_version': 'baseline-2026-11-29',
            'notice': 'Experimental prediction from a photo; not a confirmed assessment.',
          }),
          200,
        );
      }),
    );
    addTearDown(api.close);
    final container = await _pumpScreen(
      tester,
      api: api,
      picker: (_) async => XFile.fromData(bytes, name: 'citrus.png'),
    );

    final gallery = find.byTooltip('Gallery');
    await _reveal(tester, gallery);
    await tester.tap(gallery);
    await tester.pumpAndSettle();

    final preview = find.byKey(const Key('quality-preview'));
    await _reveal(tester, preview);
    await tester.tap(preview);
    await tester.pumpAndSettle();

    expect(bodies.single, contains('name="crop_slug"\r\n\r\ncitrus'));
    expect(bodies.single, contains('name="task"\r\n\r\nquality'));
    expect(bodies.single, contains('name="subtype"\r\n\r\norange'));
    expect(container.read(qualityProvider).previewLabel, 'fresh');
    expect(
      container.read(qualityProvider).previewModelVersion,
      'baseline-2026-11-29',
    );
    expect(find.byKey(const Key('quality-preview-result')), findsOneWidget);
    expect(find.text('fresh'), findsOneWidget);
    expect(find.text('Model version: baseline-2026-11-29'), findsOneWidget);
    final card = find.byKey(const Key('quality-preview-result'));
    expect(
      find.descendant(of: card, matching: find.textContaining('%')),
      findsNothing,
    );
    expect(
      find.descendant(of: card, matching: find.textContaining('confidence')),
      findsNothing,
    );
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
  });

  testWidgets('preview unavailable keeps the photo and shows a safe message', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final bytes = File('test/fixtures/scan-synthetic.png').readAsBytesSync();
    final api = EloraApiClient(
      baseUrl: 'https://example.test',
      token: (_) async => 'fixture-token',
      client: MockClient((request) async {
        expect(request.url.path, '/api/v1/scans/preview/quality');
        return http.Response(
          jsonEncode({
            'error': {
              'code': 'MODEL_UNAVAILABLE',
              'message': 'The experimental citrus quality model could not run.',
              'details': null,
            },
          }),
          503,
        );
      }),
    );
    addTearDown(api.close);
    final container = await _pumpScreen(
      tester,
      api: api,
      picker: (_) async => XFile.fromData(bytes, name: 'citrus.png'),
    );

    final camera = find.byTooltip('Camera');
    await _reveal(tester, camera);
    await tester.tap(camera);
    await tester.pumpAndSettle();

    final preview = find.byKey(const Key('quality-preview'));
    await _reveal(tester, preview);
    await tester.tap(preview);
    await tester.pumpAndSettle();

    expect(container.read(qualityProvider).previewError, 'MODEL_UNAVAILABLE');
    expect(container.read(qualityProvider).bytes, bytes);
    expect(find.byKey(const Key('quality-preview-result')), findsNothing);
    await _reveal(tester, find.byKey(const Key('quality-preview-error')));
    expect(
      find.textContaining('Preview unavailable. Your photo stays here'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
  });
}

Future<ProviderContainer> _pumpScreen(
  WidgetTester tester, {
  required EloraApiClient api,
  required Future<XFile?> Function(ImageSource source) picker,
}) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        apiProvider.overrideWithValue(api),
        authStateProvider.overrideWith((ref) => Stream.value(_VerifiedUser())),
        qualityImagePickerProvider.overrideWithValue(picker),
      ],
      child: MaterialApp(
        theme: EloraTheme.light(),
        localizationsDelegates: AppLocalizations.localizationsDelegates,
        supportedLocales: AppLocalizations.supportedLocales,
        locale: const Locale('en'),
        home: const Scaffold(body: QualityScreen()),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return ProviderScope.containerOf(tester.element(find.byType(QualityScreen)));
}

Future<void> _reveal(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) {
    await tester.scrollUntilVisible(
      finder,
      250,
      scrollable: find
          .descendant(
            of: find.byType(QualityScreen),
            matching: find.byType(Scrollable),
          )
          .first,
    );
  }
  await Scrollable.ensureVisible(tester.element(finder), alignment: 0.5);
  await tester.pumpAndSettle();
}

class _VerifiedUser extends Fake implements User {
  @override
  String get uid => 'quality-preview-user';
  @override
  bool get emailVerified => true;
}

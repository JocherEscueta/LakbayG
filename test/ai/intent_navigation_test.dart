import 'package:flutter_test/flutter_test.dart';

import 'package:tudok/domain.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Catalog catalog;

  setUpAll(() async {
    catalog = await ServiceRepository().load();
  });

  test('birth_record opens the birth document question', () {
    final engine = NavigationEngine(catalog)..startFromIntent('birth_record');

    expect(engine.current, 'birth-type');
    expect(engine.answers['start'], 'birth');
  });

  test('psa_referral opens the existing PSA referral', () {
    final engine = NavigationEngine(catalog)..startFromIntent('psa_referral');

    expect(engine.current, 'psa-referral');
    expect(engine.answers['start'], 'birth');
    expect(engine.answers['birth-type'], 'psa');
  });

  test('clearance_unspecified opens the clearance clarification referral', () {
    final engine = NavigationEngine(catalog)
      ..startFromIntent('clearance_unspecified');

    expect(engine.current, 'clearance-referral');
    expect(engine.answers['start'], 'clearance');
    expect(engine.answers['clearance-type'], 'unsure');
  });

  test('pnp_clearance retains the PNP scope question', () {
    final engine = NavigationEngine(catalog)..startFromIntent('pnp_clearance');

    expect(engine.current, 'pnp-scope');
    expect(engine.answers['start'], 'clearance');
    expect(engine.answers['clearance-type'], 'pnp');
  });

  test('nbi_clearance retains the NBI scope question', () {
    final engine = NavigationEngine(catalog)..startFromIntent('nbi_clearance');

    expect(engine.current, 'nbi-scope');
    expect(engine.answers['start'], 'clearance');
    expect(engine.answers['clearance-type'], 'nbi');
  });

  test('other_referral opens the existing general referral', () {
    final engine = NavigationEngine(catalog)..startFromIntent('other_referral');

    expect(engine.current, 'general-referral');
    expect(engine.answers['start'], 'unsure');
  });

  test('unknown intent is rejected', () {
    final engine = NavigationEngine(catalog);

    expect(
      () => engine.startFromIntent('unknown_label'),
      throwsArgumentError,
    );
  });
}

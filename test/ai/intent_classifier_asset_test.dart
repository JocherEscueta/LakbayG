import 'package:flutter_test/flutter_test.dart';
import 'package:tudok/ai/intent_classifier.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Bundled LakbayG V2 model', () {
    late IntentClassifier classifier;

    setUpAll(() async {
      classifier = await IntentClassifier.load();
    });

    test('loads the actual model asset and predicts NBI clearance', () {
      final prediction = classifier.predict('I need an NBI clearance');

      expect(prediction, isNotNull);
      expect(prediction!.label, 'nbi_clearance');
    });

    test('predicts a general birth-record request', () {
      final prediction =
          classifier.predict('I need a copy of my birth certificate');

      expect(prediction, isNotNull);
      expect(prediction!.label, 'birth_record');
    });

    test('predicts an unsupported passport request as a referral', () {
      final prediction = classifier.predict('I need a passport');

      expect(prediction, isNotNull);
      expect(prediction!.label, 'other_referral');
    });
  });
}

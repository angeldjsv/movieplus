import json
import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, override_settings
from .poster_provider import PosterError


class TMDBConfigurationTests(SimpleTestCase):
    def test_verified_token_is_saved_privately_with_existing_ca_and_not_printed(self):
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=Path(directory)):
            path = Path(directory) / '.env.tmdb.json'
            path.write_text(json.dumps({'TMDB_CA_BUNDLE': 'existing-ca.pem'}), encoding='utf-8')
            output = StringIO()
            with patch.dict(os.environ, {'TMDB_READ_ACCESS_TOKEN': 'private-test-token'}), patch('pages.poster_provider.api') as api:
                call_command('configure_tmdb', from_env=True, stdout=output)
            api.assert_called_once_with('configuration')
            self.assertEqual(json.loads(path.read_text())['TMDB_READ_ACCESS_TOKEN'], 'private-test-token')
            self.assertEqual(json.loads(path.read_text())['TMDB_CA_BUNDLE'], 'existing-ca.pem')
            self.assertNotIn('private-test-token', output.getvalue())
            self.assertEqual(len(list(Path(directory).iterdir())), 1)

    def test_invalid_credentials_do_not_replace_saved_token(self):
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=Path(directory)):
            path = Path(directory) / '.env.tmdb.json'
            path.write_text('{"TMDB_READ_ACCESS_TOKEN":"previous"}', encoding='utf-8')
            with patch.dict(os.environ, {'TMDB_READ_ACCESS_TOKEN': 'rejected'}), patch('pages.poster_provider.api', side_effect=PosterError('HTTP_401')):
                with self.assertRaises(CommandError):
                    call_command('configure_tmdb', from_env=True)
            self.assertEqual(json.loads(path.read_text())['TMDB_READ_ACCESS_TOKEN'], 'previous')

    def test_missing_or_malformed_token_is_not_sent(self):
        for token in ['', 'Bearer abc', 'abc\ndef']:
            with patch.dict(os.environ, {'TMDB_READ_ACCESS_TOKEN': token}), patch('pages.poster_provider.api') as api:
                with self.assertRaises(CommandError):
                    call_command('configure_tmdb', from_env=True)
                api.assert_not_called()

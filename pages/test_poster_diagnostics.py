from io import StringIO
import errno
import socket
import ssl
from urllib.error import URLError, HTTPError
from unittest.mock import patch, MagicMock
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from . import poster_provider


class PosterDiagnosticTests(SimpleTestCase):
    def test_standard_tls_fallback_still_requires_valid_certificate_and_hostname(self):
        with patch('pages.poster_provider.truststore', None):
            context = poster_provider.tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_native_tls_keeps_verification_enabled(self):
        with patch('pages.poster_provider.truststore') as native:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            native.SSLContext.return_value = context
            self.assertIs(poster_provider.tls_context(), context)
            native.SSLContext.assert_called_once_with(ssl.PROTOCOL_TLS_CLIENT)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)

    def test_safe_error_classification(self):
        cases = [
            (ssl.SSLCertVerificationError(1, 'private text'), 'TLS_CERTIFICATE'),
            (socket.gaierror(-2, 'private text'), 'DNS'),
            (TimeoutError(), 'TIMEOUT'),
            (PermissionError(errno.EACCES, 'private text'), 'NETWORK_PERMISSION'),
            (ConnectionRefusedError(errno.ECONNREFUSED, 'private text'), 'CONNECTION_REFUSED'),
        ]
        for error, code in cases:
            with self.subTest(code=code):
                message = poster_provider.connection_message(URLError(error))
                self.assertIn(code, message)
                self.assertNotIn('private text', message)

    @override_settings(TMDB_READ_ACCESS_TOKEN='private-test-token')
    def test_api_propagates_safe_network_and_http_errors(self):
        errors = [(URLError(socket.gaierror(-2, 'secret')), 'DNS'),
                  (HTTPError('https://api.themoviedb.org', 401, 'secret', {}, None), 'HTTP_401'),
                  (HTTPError('https://api.themoviedb.org', 403, 'secret', {}, None), 'HTTP_403')]
        for error, code in errors:
            with patch('pages.poster_provider.build_opener') as opener:
                opener.return_value.open.side_effect = error
                with self.assertRaises(poster_provider.PosterError) as caught:
                    poster_provider.api('configuration')
                self.assertIn(code, str(caught.exception))
                self.assertNotIn('private-test-token', str(caught.exception))

    @override_settings(TMDB_READ_ACCESS_TOKEN='private-test-token')
    def test_non_json_response_is_distinct(self):
        with patch('pages.poster_provider.build_opener') as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'<html>not json</html>'
            with self.assertRaisesMessage(poster_provider.PosterError, 'RESPONSE_FORMAT'):
                poster_provider.api('configuration')

    @override_settings(TMDB_READ_ACCESS_TOKEN='private-test-token')
    def test_diagnostic_command_does_not_print_token(self):
        output = StringIO()
        with patch('pages.poster_provider.api', side_effect=poster_provider.PosterError('DNS failure [DNS]')):
            call_command('diagnose_tmdb', stdout=output)
        self.assertIn('[DNS]', output.getvalue())
        self.assertNotIn('private-test-token', output.getvalue())

    @override_settings(TMDB_READ_ACCESS_TOKEN='')
    def test_unconfigured_command_does_not_make_request(self):
        output = StringIO()
        with patch('pages.poster_provider.api') as api:
            call_command('diagnose_tmdb', stdout=output)
            api.assert_not_called()
        self.assertIn('no', output.getvalue())

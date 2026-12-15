"""Redirect the URLs of languages that are no longer published.

The site used to be translated to Portuguese, so every page and gallery was
also published under ``/pt/``. Those URLs are still linked from other sites
and search engines. This plugin keeps them working by creating a redirect
from ``/<lang>/<path>/`` to the same page in the default language.

Configure it in ``conf.py``::

    LEGACY_TRANSLATIONS = ['pt']

Redirects are relative (like the ones in ``REDIRECTIONS``), so they also work
when the site is not served from ``/`` (for example, in a Read the Docs pull
request preview).
"""

import os

from nikola import utils
from nikola.plugin_categories import LateTask


class LegacyLanguageRedirects(LateTask):
    """Create redirects from removed languages to the default language."""

    name = 'legacy_language_redirects'

    def _site_paths(self):
        """Yield the path (without leading/trailing slash) of each page and gallery."""
        # Site root
        yield ''

        default_lang = self.site.config['DEFAULT_LANG']
        for post in self.site.timeline:
            link = post.permalink(lang=default_lang)
            # Only pages published in a folder (PRETTY_URLS), not external links.
            if link.startswith('/') and link.endswith('/'):
                yield link.strip('/')

        for input_folder, output_folder in self.site.config['GALLERY_FOLDERS'].items():
            for root, dirs, files in os.walk(input_folder):
                relpath = os.path.relpath(root, input_folder)
                if relpath == '.':
                    yield output_folder.strip('/')
                else:
                    yield '/'.join([output_folder.strip('/')] + relpath.split(os.sep))

    def gen_tasks(self):
        """Generate one redirect task per page and legacy language."""
        kw = {
            'legacy_translations': self.site.config.get('LEGACY_TRANSLATIONS', []),
            'output_folder': self.site.config['OUTPUT_FOLDER'],
            'filters': self.site.config['FILTERS'],
        }
        # Redirects explicitly defined in conf.py take precedence.
        explicit = {src.lstrip('/') for src, dst in self.site.config['REDIRECTIONS']}

        yield self.group_task()
        for lang in kw['legacy_translations']:
            for path in sorted(set(self._site_paths())):
                src = '/'.join(p for p in (lang, path, 'index.html') if p)
                if src in explicit:
                    continue
                # From "<lang>/<path>/index.html", go up to the site root and
                # then down to "<path>/".
                depth = src.count('/')
                dst = '../' * depth + (path + '/' if path else '')
                src_path = os.path.join(kw['output_folder'], src)
                yield utils.apply_filters({
                    'basename': self.name,
                    'name': src_path,
                    'targets': [src_path],
                    'actions': [(utils.create_redirect, (src_path, dst))],
                    'clean': True,
                    'uptodate': [utils.config_changed(kw, 'legacy_language_redirects:' + src)],
                }, kw['filters'])

# -*- coding: utf-8 -*-

# Copyright © 2015 Manuel Kaufmann

# Permission is hereby granted, free of charge, to any
# person obtaining a copy of this software and associated
# documentation files (the "Software"), to deal in the
# Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish,
# distribute, sublicense, and/or sell copies of the
# Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice
# shall be included in all copies or substantial portions of
# the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
# KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
# WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR
# PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS
# OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR
# OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
# OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
# SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

"""Directive ``fotorama``: muestra una lista de imágenes con Fotorama.

Uso::

    .. fotorama::
       :loop:
       :autoplay: 5000

       imagen1.png
       imagen2.png

Las opciones por defecto se toman de ``FOTORAMA_OPTIONS`` en conf.py y se
pueden pisar en cada directiva. Todas se pasan a Fotorama como atributos
``data-*`` (ver http://fotorama.io/customize/options/).
"""

from __future__ import division, print_function, unicode_literals

import os
from collections import OrderedDict

from docutils import nodes
from docutils.parsers.rst import Directive, directives

from nikola.plugin_categories import LateTask, RestExtension
from nikola.utils import copy_tree

try:
    from html import escape
except ImportError:  # Python 2
    from cgi import escape


def flag_to_boolean(value):
    """Parse directives.flag options."""
    return 'true'


class Plugin(RestExtension, LateTask):

    name = 'fotorama_directive'

    def set_site(self, site):
        self.site = site
        # Nikola llama a set_site una vez por cada categoría del plugin
        # (RestExtension y LateTask): agregar los hooks una sola vez.
        if not getattr(site, '_fotorama_hooks_added', False):
            site._fotorama_hooks_added = True
            site.template_hooks['extra_head'].append(
                '<link href="/assets/css/fotorama.css" rel="stylesheet" type="text/css">'
            )
            site.template_hooks['body_end'].append(
                '<script src="/assets/js/fotorama.js"></script>'
            )
        Fotorama.site = site
        directives.register_directive('fotorama', Fotorama)
        return super(Plugin, self).set_site(site)

    def gen_tasks(self):
        kw = {
            'output_folder': self.site.config['OUTPUT_FOLDER'],
        }

        # Copy the Fotorama assets (JS, CSS and sprites) to the output
        asset_folder = os.path.join(os.path.dirname(__file__), 'files')
        for task in copy_tree(asset_folder, kw['output_folder']):
            task['basename'] = str(self.name)
            yield task


class Fotorama(Directive):
    """reStructuredText directive to insert a Fotorama slideshow."""

    # http://fotorama.io/customize/options/
    option_spec = {
        'width': directives.unchanged,
        'minwidth': directives.unchanged,
        'maxwidth': directives.unchanged,
        'height': directives.unchanged,
        'minheight': directives.unchanged,
        'maxheight': directives.unchanged,
        'ratio': directives.unchanged,
        'margin': directives.nonnegative_int,
        'glimpse': directives.unchanged,
        'nav': directives.unchanged,
        'navposition': directives.unchanged,
        'navwidth': directives.unchanged,
        'thumbwidth': directives.nonnegative_int,
        'thumbheight': directives.nonnegative_int,
        'thumbmargin': directives.nonnegative_int,
        'thumbborderwidth': directives.nonnegative_int,
        'allowfullscreen': directives.unchanged,
        'fit': directives.unchanged,
        'thumbfit': directives.unchanged,
        'transition': directives.unchanged,
        'clicktransition': directives.unchanged,
        'transitionduration': directives.nonnegative_int,
        'captions': directives.unchanged,
        'hash': flag_to_boolean,
        'startindex': directives.unchanged,
        'loop': flag_to_boolean,
        'autoplay': directives.unchanged,
        'stopautoplayontouch': directives.unchanged,
        'keyboard': directives.unchanged,
        'arrows': directives.unchanged,
        'click': directives.unchanged,
        'swipe': directives.unchanged,
        'trackpad': flag_to_boolean,
        'shuffle': flag_to_boolean,
        'direction': directives.unchanged,
        'spinner': directives.unchanged,
        'shadows': directives.unchanged,
    }
    has_content = True

    def __init__(self, *args, **kwargs):
        super(Fotorama, self).__init__(*args, **kwargs)
        self.state.document.settings.record_dependencies.add(
            '####MAGIC####CONFIG:FOTORAMA_OPTIONS')

    def _get_options(self):
        options = OrderedDict(self.site.config.get('FOTORAMA_OPTIONS', {}))
        options.update(self.options)
        return options

    def run(self):
        images = [line.strip() for line in self.content if line.strip()]
        if not images:
            return []

        attributes = ' '.join(
            'data-{}="{}"'.format(name, escape(str(value), quote=True))
            for name, value in self._get_options().items()
        )
        content = ''.join(
            '<img src="{}">'.format(escape(image, quote=True))
            for image in images
        )
        output = '<div class="fotorama" {}>\n    {}\n</div>'.format(
            attributes, content)
        return [nodes.raw('', output, format='html')]

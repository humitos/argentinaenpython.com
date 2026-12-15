# -*- coding: utf-8 -*-

"""Copy the nanoGALLERY assets (JS, CSS and images) to the output folder.

Nikola 8.3 supports one plugin category per module, so this task lives
apart from the ``nanogallery`` directive.
"""

import os

from nikola.plugin_categories import LateTask
from nikola.utils import copy_tree


class CopyAssets(LateTask):

    name = 'nanogallery_assets'

    def gen_tasks(self):
        output_folder = self.site.config['OUTPUT_FOLDER']
        asset_folder = os.path.join(os.path.dirname(__file__), 'files')
        for task in copy_tree(asset_folder, output_folder):
            task['basename'] = str(self.name)
            yield task

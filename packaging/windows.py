import sys

from openstoryreader.http import main
from openstoryreader.manage import native_picker

if sys.argv[1:] == ['--pick-folder']:
    native_picker()
else:
    main()

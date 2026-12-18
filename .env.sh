#!/usr/bin/env bash

# NOTE: .env.sh not auto-added as prerequisite for current target, so that
# targets can fine-tune their parameterized triggers more precisely.

export CHAUVET_VER=0.0.1-dev
export PYTHONPATH=tool/py

# This has a subdir Charts and Source, for a copy made and updated during redo @palettes
export PALETTE_DIR=$HOME/Documents/Dev/Palettes

chauvet_all_target=(
  @build
  @check
)
chauvet_build_target=(
  @data
)
chauvet_data_target_printf=(
  "@data:rgbtab:%s"
)
chauvet_dist_target=(
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:BunsenLabs-boron
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:BunsenLabs-boron-byhex # Ordered by brightness
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Chauvet
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Chauvet-hsl
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Grayscale23
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Nord
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Solarized
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Tango
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Tango16dark
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Xorg
  #@rgbtxt:{chart,vars:{float{,:scad},24bit:py,hex}}:Xterm16
  @palettes
)
chauvet_rgbtab_recipe_target_printf=(
  "@rgbtxt:data:%s"
  "@rgbtxt:update:%s"
  "@rgbtxt:diff:%s"

  #"@rgbtxt:sass:root:%s"
  #"@rgbtxt:sass:all:%s"
  #"@rgbtxt:chart:%s"
  #"@sass:shvars:%s"
  #"@sass:tab:%s"

  #"@sass:themex:%s"
)
chauvet_rgbtab_target=(
  @rgbtab:BunsenLabs-boron
  @rgbtab:Chauvet
  @rgbtab:Chauvet-hsl
  @rgbtab:Grayscale23
  @rgbtab:Nord
  @rgbtab:Solarized
  @rgbtab:Tango
  @rgbtab:Tango16dark
  @rgbtab:Xorg
  @rgbtab:Xterm16
)

chauvet_themex_recipe_target_printf=(
)

case "${REDO_TARGET-}" in

( all|[@:]all )
  ;;

( @svg:card:* | @rgbtxt:chart:* )
    export SWATCH=180 COLS=rgbhex,hls,lab \
      LABEL_FMT="{outname} (RGB and HLS card, {count} swatches) - Chauvet v${CHAUVET_VER}"
  ;;

esac

case "${REDO_TARGET-}" in

( @svg:card:*:Chauvet.* )
    export VERSION=0.0.0-abc123
    export GRID=3,6 ;;

( @rgbtxt:chart:BunsenLabs-boron )   export GRID=9,2 ;;
( @rgbtxt:chart:BunsenLabs-boron* )  export GRID=3,6 ;;
( @rgbtxt:chart:Chauvet )            export GRID=3,6 ;;
( @rgbtxt:chart:Chauvet-hsl )        export GRID=3,6 ;;
( @rgbtxt:chart:Grayscale23 )        export GRID=6,4 ;;
( @rgbtxt:chart:Nord )               export GRID=5,4 ;;
( @rgbtxt:chart:Solarized* )         export GRID=8,2 ;;
( @rgbtxt:chart:Tango )              export GRID=6,5 ;;
( @rgbtxt:chart:Tango16dark )        export GRID=8,2 ;;
( @rgbtxt:chart:Xterm16 )            export GRID=8,2 ;;

( @rgbtxt:chart:Xorg )
    export GRID=20,38 #
    #export GRID=20,29 #
    export SWATCH=120 COLS=rgbhex
    #,hls,lab
  ;;

esac

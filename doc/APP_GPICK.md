Gpick is a handy GTK app for picking colors, and keeping a list of named swatches (with RGB hex).

### Description
It has views for Color picker, with some basic settings for picking and visual
sliders for parameter pairs in all common colorspace encodings: HSV, HSL, RGB, CMYK, Lab, LCH;
(plus an info and an input expansion at the bottom whose purpose are not entirely clear)

It has a second view for schema generation, and another for layout previews (that I do not use yet).

### Outputs
Supported formats for named palettes:

- `.gpa`: its native binary
- `.gpl`: a plain-text rgb.txt with header read by GIMP
- `.ase`: binary Adobe Swatch Exchange file
- `.txt`: an rgb.txt type (decimal columns + name) format

Also, it exports notations readable for 3D (as .mtl material) and a CSS comment
(.css) that includes the name, rgb hex, decimal and hsl values. Example:

```css
  /*
   * Stormy blue: #4c7899, rgb(76, 120, 153), hsl(107, 47%, 60%)
   */
```

And an even more complex HTML+JS version (.htm).

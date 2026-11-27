function Para(block)
  if #block.content ~= 1 then
    return
  end
  local math = block.content[1]
  if math.t ~= 'Math' or math.mathtype ~= 'DisplayMath' then
    return
  end

  -- A trailing, whole-equation tag uses the same syntax as editor previews.
  local formula, label = math.text:match('^(.-)\\tag%s*{([^{}]+)}%s*$')
  if not label then
    return
  end
  math.text = formula
  return pandoc.Div({pandoc.Para({math})},
    pandoc.Attr('', {'equation'}, {['data-number'] = label}))
end

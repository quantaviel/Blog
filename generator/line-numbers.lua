function CodeBlock(block)
  if #block.classes == 0 then
    block.classes:insert('text')
  end
  if not block.classes:includes('numberLines') then
    block.classes:insert('numberLines')
  end
  return block
end
